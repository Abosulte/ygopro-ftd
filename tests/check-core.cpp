// Headless check using exactly the server's card reader, Lua runtime and core.
#include "config.h"
#include "data_manager.h"
#include "interpreter.h"
#include "field.h"
#include "duel.h"
#include "ocgapi.h"
#include "replay.h"
#include <lzma.h>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

static unsigned errors;
static uint32_t on_log(intptr_t duel, uint32_t) {
    char text[1024]{};
    get_log_message(duel, text);
    std::cerr << text << '\n';
    ++errors;
    return 0;
}

static void require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}

static void audit() {
    const auto& cards = ygo::dataManager.GetDataTable();
    require(!cards.empty(), "empty cards.cdb");
    unsigned loaded = 0;
    bool checked_overlay = false;
    auto duel = create_duel(1);
    for (const auto& entry : cards) {
        card_data data;
        require(ygo::dataManager.GetData(entry.first, &data), "card read failed");
        // Tokens cannot be put in a deck and may have no associated Lua file.
        if ((data.type & TYPE_TOKEN) || !interpreter::is_load_script(data)) continue;
        auto path = "./script/c" + std::to_string(data.get_original_code()) + ".lua";
        int len = 0;
        auto script = read_script(path.c_str(), &len);
        if (!script || !len) {
            std::cerr << "Missing " << path << '\n';
            ++errors;
            continue;
        }
        if (!checked_overlay) {
            std::ifstream overlay("expansions/" + path.substr(2), std::ios::binary);
            if (overlay) {
                std::ifstream base(path, std::ios::binary);
                std::string original((std::istreambuf_iterator<char>(base)), {});
                std::string extension((std::istreambuf_iterator<char>(overlay)), {});
                if (!original.empty() && original != extension) {
                    require(extension == std::string(reinterpret_cast<char*>(script), len),
                            "TTT-MIX script was shadowed by base");
                    checked_overlay = true;
                }
            }
        }
        // Register the card and run initial_effect, without playing a turn.
        auto before = errors;
        new_tag_card(duel, entry.first, 0, LOCATION_DECK);
        if (errors != before) std::cerr << "While initializing " << path << '\n';
        if (++loaded % 40 == 0) {
            end_duel(duel);
            duel = create_duel(1);
        }
    }
    end_duel(duel);
    require(checked_overlay, "no overlapping TTT-MIX script checked");
    require(loaded > 0 && !errors, "script audit failed");
    std::cout << cards.size() << " cards, " << loaded << " script initializations OK\n";
}

// Tests pass compressed STOC_REPLAY payloads from our own fixture duels.
static void replay(const char* file, unsigned expected, int draws, int draw_count) {
    using namespace ygo;
    std::ifstream in(file, std::ios::binary);
    ExtendedReplayHeader header{};
    require(bool(in.read(reinterpret_cast<char*>(&header), sizeof header)), "missing header");
    auto& h = header.base;
    bool tag = h.flag & REPLAY_TAG;
    require(h.id == REPLAY_ID_YRP2 && h.version == PRO_VERSION &&
            (h.flag & REPLAY_COMPRESSED) && h.datasize && h.datasize <= MAX_REPLAY_SIZE,
            "bad YRP2 header");
    require(tag == bool(expected & DUEL_TAG_MODE), "wrong replay seats");
    std::vector<uint8_t> packed((std::istreambuf_iterator<char>(in)), {});
    std::vector<uint8_t> body(h.datasize);
    lzma_filter filters[] = {{LZMA_FILTER_LZMA1EXT, nullptr}, {LZMA_VLI_UNKNOWN, nullptr}};
    require(lzma_properties_decode(filters, nullptr, h.props, 5) == LZMA_OK, "bad YRP LZMA props");
    auto& opts = *static_cast<lzma_options_lzma*>(filters[0].options);
    lzma_set_ext_size(opts, h.datasize);
    opts.ext_flags = LZMA_LZMA1EXT_ALLOW_EOPM;
    size_t src = 0, dst = 0;
    auto status = lzma_raw_buffer_decode(filters, nullptr, packed.data(), &src, packed.size(),
                                        body.data(), &dst, body.size());
    lzma_filters_free(filters, nullptr);
    require(status == LZMA_OK && dst == body.size() && src == packed.size(), "bad YRP stream");

    size_t pos = tag ? 160 : 80;
    auto take = [&](void* value, size_t size) {
        require(pos + size <= body.size(), "truncated YRP");
        std::memcpy(value, body.data() + pos, size);
        pos += size;
    };
    DuelParameters params{};
    take(&params, sizeof params);
    require(params.duel_flag == expected && params.start_hand == 5 &&
            params.draw_count == draw_count, "wrong YRP options or starting hand");
    auto duel = create_duel_v2(header.seed_sequence);
    const auto rules = rules408::decode(header.seed_sequence);
    require(rules.status == rules408::Status::supported, "unmarked 408 replay");
    const bool zones_disabled = rules.flags & rules408::disable_zones;
    require(zones_disabled, "4088 replay missing zone rule");
    for (int p = 0; p < 2; ++p)
        set_player_info(duel, p, params.start_lp, params.start_hand, params.draw_count);
    for (int i = 0; i < (tag ? 4 : 2); ++i) {
        int player = tag ? i / 2 : i;
        for (auto location : {LOCATION_DECK, LOCATION_EXTRA}) {
            uint32_t count;
            take(&count, sizeof count);
            require(count == (location == LOCATION_DECK ? 40u : 0u), "wrong fixture deck");
            while (count--) {
                uint32_t code;
                take(&code, sizeof code);
                require(dataManager.GetDataTable().count(code), "unknown replay card");
                if (tag && i % 2) new_tag_card(duel, code, player, location);
                else new_card(duel, code, player, player, location, 0, POS_FACEDOWN_DEFENSE);
            }
        }
    }
    start_duel(duel, params.duel_flag);
    require(reinterpret_cast<::duel*>(duel)->game_field->core.duel_options == (expected & 0xffff),
            "core modified official options");
    unsigned responses = 0;
    bool first_main = false, done = false, deck_out = false;
    for (int n = 0; n < 10000 && !done; ++n) {
        auto result = process(duel);
        std::vector<uint8_t> msg((result & PROCESSOR_BUFFER_LEN) + 1);
        int len = get_message(duel, msg.data());
        require(!errors && (!len || msg[0] != MSG_RETRY), "replay desync");
        if (len >= 3 && msg[0] == MSG_WIN && msg[1] == 1 && msg[2] == 0x02)
            deck_out = true;
        if (len && msg[0] == MSG_SELECT_IDLECMD && !first_main) {
            require(msg[1] == 0 && query_field_count(duel, 0, LOCATION_HAND) == 5 + draws &&
                    query_field_count(duel, 1, LOCATION_HAND) == 5, "replayed hand mismatch");
            const auto& field = *reinterpret_cast<::duel*>(duel)->game_field;
            for (int p = 0; p < 2; ++p) {
                require(bool(field.is_location_useable(p, LOCATION_MZONE, 5)) == !zones_disabled &&
                        bool(field.is_location_useable(p, LOCATION_MZONE, 6)) == !zones_disabled &&
                        field.is_location_useable(p, LOCATION_MZONE, 0),
                        "replayed Extra Monster Zone state mismatch");
            }
            first_main = true;
        }
        if (deck_out || (result & PROCESSOR_FLAG) == PROCESSOR_END) done = true;
        if ((result & PROCESSOR_FLAG) != PROCESSOR_WAITING) continue;
        // A network surrender ends the recorded responses at the pending prompt.
        if (pos == body.size()) {
            done = true;
            break;
        }
        uint8_t size, response[SIZE_RETURN_VALUE]{};
        take(&size, 1);
        require(size, "empty response");
        take(response, size);
        set_responseb(duel, response);
        ++responses;
    }
    end_duel(duel);
    if (draw_count == 35) require(deck_out, "missing replay deck-out win");
    require(done && pos == body.size() && first_main && responses, "incomplete replay");
    std::cout << "YRP2 options 0x" << std::hex << expected << std::dec
              << ", replayed " << responses << " responses\n";
}

int main(int argc, char** argv) try {
    require(ygo::dataManager.LoadDB("cards.cdb"), "failed to load cards.cdb");
    set_card_reader(ygo::DataManager::CardReader);
    set_script_reader(ygo::DataManager::ScriptReaderEx);
    set_message_handler(on_log);
    if (argc == 1) audit();
    else {
        require(argc == 5, "check-core [file options first_draws draw_count]");
        replay(argv[1], std::stoul(argv[2]), std::stoi(argv[3]), std::stoi(argv[4]));
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
