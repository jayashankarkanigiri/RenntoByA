import React, { useContext, useEffect, useRef } from "react";
import { Alert } from "react-native";
import { BookingContext } from "@/src/context/BookingContext";

export default function BookingAlert() {
  const { requests = [], seenIds = [] } = useContext(BookingContext);
  const shownIds = useRef([]);

  useEffect(() => {
    requests.forEach((item) => {
      if (
        (item.status === "accepted" || item.status === "rejected") &&
        !shownIds.current.includes(item.id) &&
        !seenIds.includes(item.id)
      ) {
        shownIds.current.push(item.id);

        if (item.status === "accepted") {
          Alert.alert(
            "Booking Approved",
            "Your booking has been accepted"
          );
        }

        if (item.status === "rejected") {
          Alert.alert(
            "Booking Rejected",
            "Your booking has been rejected"
          );
        }
      }
    });
  }, [requests, seenIds]);

  return null;
}