#!/usr/bin/env bash
# Starts the local UrbanMove chain if needed and runs the trip tests.

cd "$(dirname "$0")/.." || exit 1

RPC_URL="http://127.0.0.1:8545"
CHAIN_DIR="$USERPROFILE/urbanmove-chain"
LOG_FILE="scripts/ganache.log"

chain_is_up() {
    curl -s -X POST -H "Content-Type: application/json" \
        --data '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":1}' \
        "$RPC_URL" | grep -q "result"
}

started_here=false

if chain_is_up; then
    echo "Ganache is already running on $RPC_URL"
else
    echo "Starting Ganache..."
    ganache --wallet.deterministic --database.dbPath "$CHAIN_DIR" > "$LOG_FILE" 2>&1 &
    ganache_pid=$!
    started_here=true

    for second in $(seq 1 30); do
        chain_is_up && break
        sleep 1
    done

    if ! chain_is_up; then
        echo "Ganache did not start. Check $LOG_FILE"
        exit 1
    fi
    echo "Ganache is running on $RPC_URL"
fi

echo "Running trip tests..."
echo
python scripts/tripTests.py
result=$?

if [ "$started_here" = true ]; then
    echo
    echo "Stopping Ganache..."
    kill "$ganache_pid" 2>/dev/null
fi

exit $result
