import BASE_URL from "@/src/config/Api";
import React, { useEffect, useState } from "react";
import { View, Text, StyleSheet, Image } from "react-native";

export default function WaitingScreen({ navigation }) {
  const [timeLeft, setTimeLeft] = useState(0);
  const email = global.ownerEmail;

  const fetchStatus = async () => {
    try {
      if (!email) {
        console.log("Email is missing");
        return;
      }

      const res = await fetch(
        `${BASE_URL}/api/check-owner-status/${email}/`
      );

      const data = await res.json();
      console.log("API Response:", data);

      if (data.status === "active") {
        navigation.replace("OwnerLoginScreen");
      } else {
        setTimeLeft(Number(data.time_left_seconds) || 0);
      }
    } catch (err) {
      console.log("Fetch error:", err);
    }
  };

  useEffect(() => {
    fetchStatus();

    const statusInterval = setInterval(() => {
      fetchStatus();
    }, 10000);

    return () => clearInterval(statusInterval);
  }, [email]);

  useEffect(() => {
    const timerInterval = setInterval(() => {
      setTimeLeft((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);

    return () => clearInterval(timerInterval);
  }, []);

  const hours = Math.floor(timeLeft / 3600);
  const minutes = Math.floor((timeLeft % 3600) / 60);
  const seconds = timeLeft % 60;

  return (
    <View style={styles.container}>
      <Image
        source={require("../../../assets/images/hourglass.png")}
        style={styles.image}
      />

      <Text style={styles.title}>Account Under Review</Text>

      <Text style={styles.subtitle}>
        We will get back to you within 2 days
      </Text>

      <Text style={styles.timer}>
        {hours}h : {minutes}m : {seconds}s
      </Text>

    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#ffffff", // Pure white to match image background
    padding: 20,
  },
  image: {
    width: 180,
    height: 180,
    marginBottom: 30,
  },
  title: {
    fontSize: 28,
    fontWeight: "bold",
    color: "#1e293b",
    marginTop: 10,
    textAlign: "center",
  },
  subtitle: {
    marginTop: 15,
    fontSize: 16,
    color: "#64748b",
    textAlign: "center",
    lineHeight: 24,
  },
  timer: {
    marginTop: 30,
    fontSize: 24,
    color: "#3094c7",
    fontWeight: "bold",
    backgroundColor: "#e0f2fe",
    paddingVertical: 10,
    paddingHorizontal: 20,
    borderRadius: 12,
    overflow: "hidden",
  },
});