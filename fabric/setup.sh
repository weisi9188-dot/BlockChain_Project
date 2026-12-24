#!/usr/bin/env bash
# Linux amd64. Install into the specified private cache, never /usr/local.
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
cd "$1"
fetch() {
    local hash=$1 name=$2 url=$3
    if [[ ! -f "$name" ]] || ! echo "$hash  $name" | sha256sum -c --quiet - 2>/dev/null; then
        curl --retry 2 --max-time 650 -fsSL "$url" -o "$name.download"
        echo "$hash  $name.download" | sha256sum -c -
        mv "$name.download" "$name"
    fi
    tar xzf "$name"
}
fetch 625e6b3f7170876645a980a9c5813c1bba8b3182ba2d06f002b8dcbb599b9f1f go.tgz \
    https://dl.google.com/go/go1.26.12.linux-amd64.tar.gz &
pid=$!
fetch a02488a6c08992f841f0b100c3654fb71f234a9daff67a3bb476fa3b6d59221c fabric.tgz \
    https://github.com/hyperledger/fabric/releases/download/v2.5.17/hyperledger-fabric-linux-amd64-2.5.17.tar.gz
wait "$pid"
export PATH="$PWD/go/bin:$PATH" GOPATH="$PWD/gopath" GOCACHE="$PWD/go-cache" GOMAXPROCS=4
out="$PWD"
cd "$src/contract"
go build -mod=readonly -o "$out/audit" .
