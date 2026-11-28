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

    mapping(uint => Trip) public trips;
    mapping(address => bool) public verifiedDrivers;

    event DriverVerified(address driver);
    event DriverSuspended(address driver);
    event TripRequested(uint tripId, address passenger, address driver, uint fare);

    modifier onlyCompany() {
        require(msg.sender == company, "Only UrbanMove can do this");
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
}
