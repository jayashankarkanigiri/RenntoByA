import React, { createContext, useState, useEffect, useRef } from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";
import BASE_URL from "@/src/config/Api";

export const BookingContext = createContext();

export const BookingProvider = ({ children }) => {
  const [requests, setRequests] = useState([]);
  const [userEmail, setUserEmail] = useState(null);
  const [seenIds, setSeenIds] = useState([]);
  const [clearedIds, setClearedIds] = useState([]);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const ws = useRef(null);

  // 1. Initial Data Load
  useEffect(() => {
    const loadData = async () => {
      try {
        const tenant = await AsyncStorage.getItem("tenantEmail");
        const owner = await AsyncStorage.getItem("ownerEmail");
        const storedSeen = await AsyncStorage.getItem("notificationSeenIds");
        const storedCleared = await AsyncStorage.getItem("notificationClearedIds");

        if (tenant || owner) setUserEmail(tenant || owner);
        if (storedSeen) setSeenIds(JSON.parse(storedSeen));
        if (storedCleared) setClearedIds(JSON.parse(storedCleared));
      } catch (e) {
        console.log("Error loading context data:", e);
      }
    };
    loadData();
  }, []);

  // 2. WebSocket Connection Management
  useEffect(() => {
    if (!userEmail) return;

    const wsUrl = BASE_URL.replace(/^http/, "ws") + `/ws/notifications/${userEmail}/`;
    const connectWS = () => {
      console.log("Connecting WebSocket:", wsUrl);
      ws.current = new WebSocket(wsUrl);

      ws.current.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          setRefreshTrigger((prev) => prev + 1);
          if (data.id && data.status) {
            setRequests((prev) =>
              prev.map((r) =>
                r.id === data.id ? { ...r, status: data.status } : r
              )
            );
          }
        } catch (err) {
          console.log("WS Message Error:", err);
        }
      };

      ws.current.onclose = () => setTimeout(connectWS, 3000);
    };
    connectWS();
    return () => ws.current?.close();
  }, [userEmail]);

  // Handle Marking As Seen
  const markAllAsSeen = async () => {
    const newIds = requests.map((r) => r.id);
    const uniqueIds = Array.from(new Set([...seenIds, ...newIds]));
    setSeenIds(uniqueIds);
    try {
      await AsyncStorage.setItem("notificationSeenIds", JSON.stringify(uniqueIds));
    } catch (e) {
      console.log("Error saving seenIds:", e);
    }
  };

  // NEW: Handle Clearing (Hiding) All Notifications
  const clearAllNotifications = async () => {
    const newIds = requests.map((r) => r.id);
    const uniqueIds = Array.from(new Set([...clearedIds, ...newIds]));
    setClearedIds(uniqueIds);
    try {
      await AsyncStorage.setItem("notificationClearedIds", JSON.stringify(uniqueIds));
    } catch (e) {
      console.log("Error clearing notifications:", e);
    }
  };

  // Refined Pending Count: Task-based for owners, Alert-based for tenants
  const pendingCount = requests.filter((r) => {
    if (clearedIds.includes(r.id)) return false;
    const status = (r.status || "").toLowerCase();

    // Owner logic: count pending actions (room needs allotment or final decide)
    const isOwnerTask = ["pending", "allotted"].includes(status);
    
    // Tenant logic: count unseen decisions
    const isTenantAlert = ["accepted", "rejected"].includes(status) && !seenIds.includes(r.id);

    return isOwnerTask || isTenantAlert;
  }).length;

  return (
    <BookingContext.Provider
      value={{
        requests,
        setRequests,
        pendingCount,
        userEmail,
        setUserEmail,
        refreshTrigger,
        setRefreshTrigger,
        markAllAsSeen,
        clearAllNotifications,
        clearedIds,
        seenIds,
      }}
    >
      {children}
    </BookingContext.Provider>
  );
};