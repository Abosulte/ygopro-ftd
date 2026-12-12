ARG DEBIAN=debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
FROM ${DEBIAN} AS builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git curl python3 xz-utils build-essential cmake \
    libsqlite3-dev libevent-dev liblzma-dev mono-devel mono-xbuild
WORKDIR /src
COPY CMakeLists.txt upstream.lock ./
COPY config/ config/
COPY expansions/script/special.lua expansions/script/special.lua
COPY patches/ patches/
COPY native/ native/
COPY tests/ tests/
ARG JOBS=4
RUN bash native/build.sh /build /opt/408

FROM ${DEBIAN}
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates python3 libstdc++6 libsqlite3-0 libevent-2.1-7 libevent-pthreads-2.1-7 \
    liblzma5 mono-runtime libmono-system-web4.0-cil libmono-system-data4.0-cil \
    libmono-system-runtime-serialization4.0-cil libmono-system-transactions4.0-cil \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --user-group --create-home --uid 10001 duel \
    && install -d -m 700 -o duel -g duel /opt/408/state
ENV LANG=C.UTF-8
WORKDIR /opt/408
COPY --from=builder --chown=duel:duel /opt/408/ ./
USER duel
EXPOSE 4088 7912 7922
CMD ["bash", "start.sh"]
