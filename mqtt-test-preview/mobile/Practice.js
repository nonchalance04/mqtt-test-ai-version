import { Text, View } from 'react-native';
import { useSensors } from './useSensors';

export default function Practice() {
  const { snapshot, connection } = useSensors();
  const readings = snapshot?.latest ?? [];
  const temperature = readings.find(item => item.sensor_type === 'temperature');

  return (
    <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 12 }}>
      <Text>{connection}</Text>
      <Text style={{ fontSize: 28, fontWeight: 'bold' }}>My garden</Text>
      <Text>Air temperature: {temperature?.value ?? '—'} °C</Text>
      {/* Add humidity and soil moisture here as you follow the README. */}
    </View>
  );
}
