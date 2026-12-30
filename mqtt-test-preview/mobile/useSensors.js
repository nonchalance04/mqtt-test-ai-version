import { useEffect, useState } from 'react';
import { Platform } from 'react-native';

// The Android emulator reaches the development computer at 10.0.2.2.
const host = Platform.OS === 'android' ? '10.0.2.2' : '127.0.0.1';
const url = process.env.EXPO_PUBLIC_WS_URL || `ws://${host}:8001/ws`;

export function useSensors() {
  const [snapshot, setSnapshot] = useState(null);
  const [connection, setConnection] = useState('Connecting');

  useEffect(() => {
    let socket;
    let timer;
    let stopped = false;

    function connect() {
      socket = new WebSocket(url);
      // The backend sends a complete snapshot every second.
      function watchForSilence() {
        clearTimeout(timer);
        timer = setTimeout(() => socket.close(), 8000);
      }
      watchForSilence();

      socket.onmessage = (event) => {
        if (stopped) return;
        try {
          const data = JSON.parse(event.data);
          if (!Array.isArray(data.latest) || !Array.isArray(data.zones) || !data.status) {
            throw new Error('Invalid sensor snapshot');
          }
          setSnapshot(data);
          setConnection('Connected');
          watchForSilence();
        } catch {
          socket.close();
        }
      };

      socket.onclose = () => {
        if (stopped) return;
        clearTimeout(timer);
        setConnection('Offline');
        timer = setTimeout(connect, 3000);
      };
    }

    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket.close();
    };
  }, []);

  return { snapshot, connection };
}
