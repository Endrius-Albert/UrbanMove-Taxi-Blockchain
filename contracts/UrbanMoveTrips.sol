// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract UrbanMoveTrips {

    enum TripStatus { Requested, Accepted, InProgress, Finished, Cancelled }

    struct Trip {
        address passenger;
        address driver;
        uint fare;
        string pickupArea;
        string dropoffArea;
        TripStatus status;
        uint requestedAt;
    }

    address public company;
    uint public totalTrips;
    uint public constant LATE_CANCEL_FEE = 10;

    mapping(uint => Trip) public trips;
    mapping(address => bool) public verifiedDrivers;
    mapping(uint => bool) public tripRated;
    mapping(address => uint) public ratingTotal;
    mapping(address => uint) public ratingCount;

    event DriverVerified(address driver);
    event DriverSuspended(address driver);
    event TripRequested(uint tripId, address passenger, address driver, uint fare);
    event TripAccepted(uint tripId, address driver);
    event TripStarted(uint tripId);
    event PaymentReleased(uint tripId, address driver, uint amount);
    event TripCancelled(uint tripId, address cancelledBy, uint refund, uint driverShare);
    event DriverRated(uint tripId, address driver, uint stars);

    modifier onlyCompany() {
        require(msg.sender == company, "Only UrbanMove can do this");
        _;
    }

    modifier tripExists(uint tripId) {
        require(tripId > 0 && tripId <= totalTrips, "Trip not found");
        _;
    }

    constructor() {
        company = msg.sender;
    }

    function verifyDriver(address driver) public onlyCompany {
        require(driver != address(0), "Invalid address");
        require(!verifiedDrivers[driver], "Driver already verified");
        verifiedDrivers[driver] = true;
        emit DriverVerified(driver);
    }

    function suspendDriver(address driver) public onlyCompany {
        require(verifiedDrivers[driver], "Driver is not verified");
        verifiedDrivers[driver] = false;
        emit DriverSuspended(driver);
    }

    function requestTrip(address driver, string memory pickupArea, string memory dropoffArea) public payable returns (uint) {
        require(verifiedDrivers[driver], "Driver is not verified");
        require(msg.sender != driver, "Driver and passenger must be different");
        require(msg.value > 0, "Fare must be paid upfront");
        require(bytes(pickupArea).length > 0 && bytes(dropoffArea).length > 0, "Pickup and drop-off areas are required");

        totalTrips++;
        trips[totalTrips] = Trip(msg.sender, driver, msg.value, pickupArea, dropoffArea, TripStatus.Requested, block.timestamp);

        emit TripRequested(totalTrips, msg.sender, driver, msg.value);
        return totalTrips;
    }

    function escrowBalance() public view returns (uint) {
        return address(this).balance;
    }

    function acceptTrip(uint tripId) public tripExists(tripId) {
        Trip storage trip = trips[tripId];
        require(msg.sender == trip.driver, "Only the assigned driver can accept");
        require(verifiedDrivers[msg.sender], "Driver is not verified");
        require(trip.status == TripStatus.Requested, "Trip is not waiting for a driver");

        trip.status = TripStatus.Accepted;
        emit TripAccepted(tripId, msg.sender);
    }

    function startTrip(uint tripId) public tripExists(tripId) {
        Trip storage trip = trips[tripId];
        require(msg.sender == trip.driver, "Only the assigned driver can start");
        require(trip.status == TripStatus.Accepted, "Trip must be accepted first");

        trip.status = TripStatus.InProgress;
        emit TripStarted(tripId);
    }

    function confirmArrival(uint tripId) public tripExists(tripId) {
        Trip storage trip = trips[tripId];
        require(msg.sender == trip.passenger, "Only the passenger can confirm arrival");
        require(trip.status == TripStatus.InProgress, "Trip is not in progress");

        trip.status = TripStatus.Finished;
        sendPayment(trip.driver, trip.fare);
        emit PaymentReleased(tripId, trip.driver, trip.fare);
    }

    function cancelTrip(uint tripId) public tripExists(tripId) {
        Trip storage trip = trips[tripId];
        require(msg.sender == trip.passenger || msg.sender == trip.driver, "Only the passenger or driver can cancel");
        require(trip.status == TripStatus.Requested || trip.status == TripStatus.Accepted, "Trip can no longer be cancelled");

        uint driverShare = 0;
        if (msg.sender == trip.passenger && trip.status == TripStatus.Accepted) {
            driverShare = (trip.fare * LATE_CANCEL_FEE) / 100;
        }
        uint refund = trip.fare - driverShare;

        trip.status = TripStatus.Cancelled;
        sendPayment(trip.passenger, refund);
        if (driverShare > 0) {
            sendPayment(trip.driver, driverShare);
        }
        emit TripCancelled(tripId, msg.sender, refund, driverShare);
    }

    function rateDriver(uint tripId, uint stars) public tripExists(tripId) {
        Trip storage trip = trips[tripId];
        require(msg.sender == trip.passenger, "Only the passenger can rate");
        require(trip.status == TripStatus.Finished, "Trip is not finished");
        require(!tripRated[tripId], "Trip already rated");
        require(stars >= 1 && stars <= 5, "Stars must be between 1 and 5");

        tripRated[tripId] = true;
        ratingTotal[trip.driver] += stars;
        ratingCount[trip.driver]++;
        emit DriverRated(tripId, trip.driver, stars);
    }

    function sendPayment(address to, uint amount) private {
        (bool sent, ) = payable(to).call{value: amount}("");
        require(sent, "Payment failed");
    }
}
