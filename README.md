# UrbanMove Taxi Blockchain

CA2 for Distributed Digital Transactions, CCT College Dublin (Lecturer: Dr. Muhammad Iqbal).
Student: Endrius Alberto Mazui Noronha (2024241).

A prototype smart contract for UrbanMove Taxi Services in Ireland. It handles a taxi booking from request to payment: the passenger pays the fare up front, the contract holds it in escrow, and the driver is paid automatically when the passenger confirms arrival. Cancellations follow fixed refund rules, and only drivers verified by UrbanMove can take trips.

## What the contract does

| Function | Who calls it | What happens |
|---|---|---|
| `verifyDriver` / `suspendDriver` | UrbanMove | Adds or removes a licensed driver |
| `requestTrip` | Passenger | Books a trip with a verified driver and pays the fare into escrow |
| `acceptTrip` | Driver | Accepts the trip |
| `startTrip` | Driver | Starts the journey |
| `confirmArrival` | Passenger | Finishes the trip and releases the fare to the driver |
| `cancelTrip` | Passenger or driver | Refunds the fare: 100% before acceptance, 90/10 if the passenger cancels late, 100% if the driver cancels |
| `rateDriver` | Passenger | Rates the driver from 1 to 5, once per finished trip |
| `escrowBalance` | Anyone | Shows how much ETH the contract is holding |

Trip states: `Requested → Accepted → InProgress → Finished`, or `Cancelled`.
Only an Eircode routing area (for example D02) is stored for pickup and drop off, so no exact address or personal data goes on chain.

## Tools

Solidity 0.8.20+ (Remix IDE) · Ganache CLI v7.9.2 · MetaMask · Python 3 with web3.py and py-solc-x · Bash (Git Bash on Windows)

## Folders

| Folder | Content |
|---|---|
| `contracts/` | `UrbanMoveTrips.sol`, the smart contract |
| `scripts/` | `tripTests.py` (52 automated test scenarios) and `runTests.sh` (starts Ganache and runs the tests) |
| `screenshots/` | Evidence of every step run in Remix, MetaMask and the terminal |
| `diagram/` | Question 3 diagram: how blockchain improves passenger satisfaction |

## How to run

1. Install the Python packages:
   ```
   python -m pip install web3 py-solc-x
   ```
2. Start Ganache with fixed accounts (PowerShell):
   ```
   ganache --wallet.deterministic --database.dbPath "$env:USERPROFILE\urbanmove-chain"
   ```
   RPC: `http://127.0.0.1:8545` · Chain ID: `1337`
3. Run the tests from the repository folder:
   ```
   python scripts/tripTests.py
   ```
   Or let the shell script start Ganache, run the tests and stop it again:
   ```
   bash scripts/runTests.sh
   ```

To try it by hand, open the contract in Remix, choose "Browser Extension: MetaMask" connected to Ganache, and deploy from the UrbanMove account.

## Results

The Python script deploys a fresh contract and checks every success and error path in six groups: driver verification, trip requests and escrow, trip flow and payment, rating, cancellation and refunds, and driver suspension.

Result: **52 of 52 results as expected** (see `screenshots/09 Script results part 2.png`).
