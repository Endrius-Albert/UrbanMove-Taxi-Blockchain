from decimal import Decimal
from pathlib import Path

from solcx import compile_source, get_installed_solc_versions, install_solc
from web3 import Web3
from web3.logs import DISCARD

GANACHE_URL = "http://127.0.0.1:8545"
SOLC_VERSION = "0.8.20"
CONTRACT_PATH = Path(__file__).resolve().parent.parent / "contracts" / "UrbanMoveTrips.sol"

ONE_ETH = Web3.to_wei(1, "ether")
EMPTY_ADDRESS = "0x0000000000000000000000000000000000000000"
STATUS_NAMES = ["Requested", "Accepted", "InProgress", "Finished", "Cancelled"]

w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
results = []


def compile_contract():
    installed = [str(version) for version in get_installed_solc_versions()]
    if SOLC_VERSION not in installed:
        install_solc(SOLC_VERSION)
    compiled = compile_source(
        CONTRACT_PATH.read_text(),
        output_values=["abi", "bin"],
        solc_version=SOLC_VERSION,
        evm_version="shanghai",
    )
    _, artifact = compiled.popitem()
    return artifact["abi"], artifact["bin"]


def eth(wei):
    return f"{Decimal(Web3.from_wei(wei, 'ether')).normalize():f} ETH"


def short_reason(error):
    text = str(getattr(error, "message", "") or error)
    if "revert " in text:
        text = text.split("revert ")[-1]
    return text.replace("execution reverted: ", "").strip(" '\"")


def events_in(trips, receipt):
    names = []
    for item in trips.abi:
        if item["type"] == "event":
            if trips.events[item["name"]]().process_receipt(receipt, errors=DISCARD):
                names.append(item["name"])
    return ", ".join(names)


def send(trips, action, sender, value=0):
    try:
        tx_hash = action.transact({"from": sender, "value": value})
    except Exception as error:
        return "Reverted: " + short_reason(error), None
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    if receipt.status == 0:
        return "Reverted", receipt
    return "OK: " + events_in(trips, receipt), receipt


def refund_split(trips, receipt):
    args = trips.events.TripCancelled().process_receipt(receipt)[0]["args"]
    return f"refund {eth(args['refund'])}, driver {eth(args['driverShare'])}"


def show(scenario, who, outcome, expected):
    passed = outcome == expected
    results.append(passed)
    number = str(len(results)).zfill(2)
    print(f"{number:<4}{scenario:<44}{who:<11}{outcome:<52}{'PASS' if passed else 'FAIL'}")


def main():
    if not w3.is_connected():
        print("Ganache is not running on", GANACHE_URL)
        return

    company, driver, passenger = w3.eth.accounts[:3]

    abi, bytecode = compile_contract()
    tx_hash = w3.eth.contract(abi=abi, bytecode=bytecode).constructor().transact({"from": company})
    deployed = w3.eth.wait_for_transaction_receipt(tx_hash)
    trips = w3.eth.contract(address=deployed.contractAddress, abi=abi)
    f = trips.functions

    print("UrbanMove Trips - automated test run on Ganache")
    print(f"Chain ID {w3.eth.chain_id} | Contract {trips.address} | Block {deployed.blockNumber}")
    print(f"UrbanMove {company}\nDriver    {driver}\nPassenger {passenger}\n")
    print(f"{'#':<4}{'Scenario':<44}{'Account':<11}{'Result':<52}Check")
    print("-" * 115)

    print("[A] Driver verification")
    show("Company address is set on deploy", "Any",
         "UrbanMove" if f.company().call() == company else f.company().call(), "UrbanMove")
    show("Verify driver", "UrbanMove",
         send(trips, f.verifyDriver(driver), company)[0], "OK: DriverVerified")
    show("Driver appears as verified", "Any", str(f.verifiedDrivers(driver).call()), "True")
    show("Verify the same driver again", "UrbanMove",
         send(trips, f.verifyDriver(driver), company)[0], "Reverted: Driver already verified")
    show("Verify the empty address", "UrbanMove",
         send(trips, f.verifyDriver(EMPTY_ADDRESS), company)[0], "Reverted: Invalid address")
    show("Passenger tries to verify a driver", "Passenger",
         send(trips, f.verifyDriver(passenger), passenger)[0], "Reverted: Only UrbanMove can do this")

    print("[B] Trip request and escrow")
    show("Request trip 1 paying 1 ETH upfront", "Passenger",
         send(trips, f.requestTrip(driver, "D02", "D18"), passenger, ONE_ETH)[0], "OK: TripRequested")
    show("Fare is held in escrow", "Any", eth(f.escrowBalance().call()), "1 ETH")
    show("Request trip without paying", "Passenger",
         send(trips, f.requestTrip(driver, "D02", "D18"), passenger)[0], "Reverted: Fare must be paid upfront")
    show("Request trip with no drop-off area", "Passenger",
         send(trips, f.requestTrip(driver, "D02", ""), passenger, ONE_ETH)[0],
         "Reverted: Pickup and drop-off areas are required")
    show("Request trip with unverified driver", "Passenger",
         send(trips, f.requestTrip(company, "D02", "D18"), passenger, ONE_ETH)[0],
         "Reverted: Driver is not verified")
    show("Driver requests a trip with himself", "Driver",
         send(trips, f.requestTrip(driver, "D02", "D18"), driver, ONE_ETH)[0],
         "Reverted: Driver and passenger must be different")

    print("[C] Trip flow and payment release")
    show("Passenger tries to accept trip 1", "Passenger",
         send(trips, f.acceptTrip(1), passenger)[0], "Reverted: Only the assigned driver can accept")
    show("Start trip 1 before accepting", "Driver",
         send(trips, f.startTrip(1), driver)[0], "Reverted: Trip must be accepted first")
    show("Accept trip 1", "Driver",
         send(trips, f.acceptTrip(1), driver)[0], "OK: TripAccepted")
    show("Accept trip 1 again", "Driver",
         send(trips, f.acceptTrip(1), driver)[0], "Reverted: Trip is not waiting for a driver")
    show("Passenger tries to start trip 1", "Passenger",
         send(trips, f.startTrip(1), passenger)[0], "Reverted: Only the assigned driver can start")
    show("Confirm arrival before trip starts", "Passenger",
         send(trips, f.confirmArrival(1), passenger)[0], "Reverted: Trip is not in progress")
    show("Start trip 1", "Driver",
         send(trips, f.startTrip(1), driver)[0], "OK: TripStarted")
    show("Driver tries to confirm arrival", "Driver",
         send(trips, f.confirmArrival(1), driver)[0], "Reverted: Only the passenger can confirm arrival")
    balance_before = w3.eth.get_balance(driver)
    show("Confirm arrival of trip 1", "Passenger",
         send(trips, f.confirmArrival(1), passenger)[0], "OK: PaymentReleased")
    show("Driver wallet received the fare", "Driver",
         eth(w3.eth.get_balance(driver) - balance_before), "1 ETH")
    show("Escrow is empty after payment", "Any", eth(f.escrowBalance().call()), "0 ETH")
    show("Trip 1 status", "Any", STATUS_NAMES[f.trips(1).call()[5]], "Finished")
    show("Accept a trip that does not exist", "Driver",
         send(trips, f.acceptTrip(99), driver)[0], "Reverted: Trip not found")

    print("[D] Driver rating")
    show("Driver tries to rate himself", "Driver",
         send(trips, f.rateDriver(1, 5), driver)[0], "Reverted: Only the passenger can rate")
    show("Rate with 6 stars", "Passenger",
         send(trips, f.rateDriver(1, 6), passenger)[0], "Reverted: Stars must be between 1 and 5")
    show("Rate trip 1 with 5 stars", "Passenger",
         send(trips, f.rateDriver(1, 5), passenger)[0], "OK: DriverRated")
    show("Driver rating total / count", "Any",
         f"{f.ratingTotal(driver).call()} stars / {f.ratingCount(driver).call()} rating", "5 stars / 1 rating")
    show("Rate trip 1 again", "Passenger",
         send(trips, f.rateDriver(1, 4), passenger)[0], "Reverted: Trip already rated")

    print("[E] Cancellation and refunds")
    show("Request trip 2", "Passenger",
         send(trips, f.requestTrip(driver, "D04", "D08"), passenger, ONE_ETH)[0], "OK: TripRequested")
    outcome, receipt = send(trips, f.cancelTrip(2), passenger)
    show("Passenger cancels before acceptance", "Passenger", outcome, "OK: TripCancelled")
    show("Refund split for trip 2", "Any", refund_split(trips, receipt), "refund 1 ETH, driver 0 ETH")
    show("Request trip 3", "Passenger",
         send(trips, f.requestTrip(driver, "D06", "D15"), passenger, ONE_ETH)[0], "OK: TripRequested")
    show("Accept trip 3", "Driver",
         send(trips, f.acceptTrip(3), driver)[0], "OK: TripAccepted")
    outcome, receipt = send(trips, f.cancelTrip(3), passenger)
    show("Passenger cancels after acceptance", "Passenger", outcome, "OK: TripCancelled")
    show("Refund split for trip 3", "Any", refund_split(trips, receipt), "refund 0.9 ETH, driver 0.1 ETH")
    show("Request trip 4", "Passenger",
         send(trips, f.requestTrip(driver, "D01", "D12"), passenger, ONE_ETH)[0], "OK: TripRequested")
    show("Accept trip 4", "Driver",
         send(trips, f.acceptTrip(4), driver)[0], "OK: TripAccepted")
    outcome, receipt = send(trips, f.cancelTrip(4), driver)
    show("Driver cancels after acceptance", "Driver", outcome, "OK: TripCancelled")
    show("Refund split for trip 4", "Any", refund_split(trips, receipt), "refund 1 ETH, driver 0 ETH")
    show("Cancel a finished trip", "Passenger",
         send(trips, f.cancelTrip(1), passenger)[0], "Reverted: Trip can no longer be cancelled")
    show("Company tries to cancel a trip", "UrbanMove",
         send(trips, f.cancelTrip(1), company)[0], "Reverted: Only the passenger or driver can cancel")
    show("Rate a cancelled trip", "Passenger",
         send(trips, f.rateDriver(2, 5), passenger)[0], "Reverted: Trip is not finished")

    print("[F] Driver suspension")
    show("Request trip 5", "Passenger",
         send(trips, f.requestTrip(driver, "D02", "D18"), passenger, ONE_ETH)[0], "OK: TripRequested")
    show("Suspend driver", "UrbanMove",
         send(trips, f.suspendDriver(driver), company)[0], "OK: DriverSuspended")
    show("Driver appears as verified", "Any", str(f.verifiedDrivers(driver).call()), "False")
    show("Suspend the same driver again", "UrbanMove",
         send(trips, f.suspendDriver(driver), company)[0], "Reverted: Driver is not verified")
    show("Suspended driver tries to accept trip 5", "Driver",
         send(trips, f.acceptTrip(5), driver)[0], "Reverted: Driver is not verified")
    show("Request trip with suspended driver", "Passenger",
         send(trips, f.requestTrip(driver, "D02", "D18"), passenger, ONE_ETH)[0],
         "Reverted: Driver is not verified")
    show("Passenger cancels trip 5", "Passenger",
         send(trips, f.cancelTrip(5), passenger)[0], "OK: TripCancelled")
    show("Escrow is empty at the end", "Any", eth(f.escrowBalance().call()), "0 ETH")

    print("-" * 115)
    print(f"{results.count(True)} of {len(results)} results as expected | Trips created: {f.totalTrips().call()}")


if __name__ == "__main__":
    main()
