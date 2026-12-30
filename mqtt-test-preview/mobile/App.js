import { useState } from 'react';
import { Pressable, ScrollView, StatusBar, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import ChevronDown from 'lucide-react-native/icons/chevron-down';
import Cpu from 'lucide-react-native/icons/cpu';
import Droplet from 'lucide-react-native/icons/droplet';
import Droplets from 'lucide-react-native/icons/droplets';
import Info from 'lucide-react-native/icons/info';
import Sprout from 'lucide-react-native/icons/sprout';
import Thermometer from 'lucide-react-native/icons/thermometer';
import Svg, { Circle } from 'react-native-svg';
import Landscape from './Landscape';
import { useSensors } from './useSensors';
import { styles as s } from './styles';

export default function App() {
  const { snapshot, connection } = useSensors();
  const [showInfo, setShowInfo] = useState(false);
  const online = connection === 'Connected';
  const readings = snapshot?.latest ?? [];
  const temperature = readings.find(item => item.sensor_type === 'temperature');
  const humidity = readings.find(item => item.sensor_type === 'humidity');

  return (
    <SafeAreaProvider>
      <SafeAreaView style={s.screen}>
        <StatusBar barStyle="dark-content" />
        <ScrollView contentContainerStyle={s.page}>
          <View style={s.row}>
            <View style={s.group}>
              <View style={s.logo}><Sprout size={25} color="white" /></View>
              <Text style={s.brand}>Fieldview</Text>
            </View>
            <View style={[s.badge, !online && s.warning]}>
              <View style={[s.dot, !online && s.amber]} />
              <Text style={[s.badgeText, !online && s.brown]}>{connection}</Text>
            </View>
          </View>

          {!online && (
            <Text style={s.notice}>
              {connection === 'Connecting' ? 'Connecting to the sensor stream…'
                : 'Stream offline. Retrying automatically.'}
              {snapshot && ' Showing saved readings.'}
            </Text>
          )}

          <View style={s.hero}>
            <View style={s.art}><Landscape /></View>
            <View style={s.airRow}>
              <Thermometer color="#cfebdb" size={18} />
              <Text style={s.airLabel}>Air temperature</Text>
            </View>
            <Text style={s.temperature}>
              {temperature?.value.toFixed(1) ?? '—'}<Text style={s.unit}> °C</Text>
            </Text>
            <View style={s.airRow}>
              <Droplets color="#cfebdb" size={18} />
              <Text style={s.humidity}>{humidity?.value.toFixed(1) ?? '—'}% humidity</Text>
            </View>
          </View>
          {online && [temperature, humidity].some(item => item?.reception.status !== 'FRESH') && (
            <Text style={s.notice}>
              Air temperature · {received(temperature)}{'\n'}Humidity · {received(humidity)}
            </Text>
          )}

          <View style={s.section}>
            <View style={s.row}>
              <Text style={s.heading}>Soil moisture</Text>
              <Pressable accessibilityRole="button" accessibilityLabel="About soil moisture"
                accessibilityState={{ expanded: showInfo }} hitSlop={10} onPress={() => setShowInfo(!showInfo)}>
                <Info size={20} color="#50695e" />
              </Pressable>
            </View>
            <Text style={s.muted}>Relative moisture · Demo calibration</Text>
            {showInfo && (
              <Text style={s.info}>
                ADC is the raw probe reading. The backend uses each probe’s dry and wet
                reference values to calculate relative moisture. This percentage does
                not measure water by volume.
              </Text>
            )}
          </View>

          {snapshot?.zones.map(zone => (
            <ZoneCard key={zone} zone={zone} online={online}
              reading={readings.find(item => item.sensor_type === 'soil_moisture' && item.zone_id === zone)} />
          ))}
          {!snapshot && <Text style={s.muted}>Zones will appear when the stream connects.</Text>}

          {snapshot && <Device status={snapshot.status} online={online} />}
        </ScrollView>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

function received(reading) {
  if (!reading) return 'Waiting for data';
  const { age, status } = reading.reception;
  if (status === 'NO_RECENT_DATA') return 'No recent data';
  if (status === 'STALE') return `Stale · ${age}s ago`;
  return age < 2 ? 'Just received' : `Received ${age}s ago`;
}

function ZoneCard({ zone, reading, online }) {
  const percent = reading?.calibration?.value;
  const fresh = online && reading?.reception.status === 'FRESH';
  const color = fresh ? '#14815f' : '#859690';
  const circumference = 2 * Math.PI * 27;

  return (
    <View style={[s.card, s.group]}>
      <View style={s.gauge}>
        <Svg width={62} height={62} viewBox="0 0 62 62">
          <Circle cx="31" cy="31" r="27" fill="#f5faf6" stroke="#e1eee7" strokeWidth="5" />
          {percent > 0 && (
            <Circle cx="31" cy="31" r="27" fill="none" stroke={color} strokeWidth="5"
              strokeLinecap="round" strokeDasharray={[circumference, circumference]}
              strokeDashoffset={circumference * (1 - percent / 100)} transform="rotate(-90 31 31)" />
          )}
        </Svg>
        <View style={s.icon}><Droplet color={color} size={23} /></View>
      </View>
      <View style={s.grow}>
        <Text style={s.name}>Zone {zone}</Text>
        <Text style={[s.muted, !fresh && s.brown]}>
          {online ? received(reading) : 'Offline'}
        </Text>
      </View>
      <View style={s.right}>
        <Text style={s.percent}>{percent == null ? '—' : `${percent.toFixed(1)}%`}</Text>
        <Text style={s.muted}>{reading ? `${reading.value} ADC` : '— ADC'}</Text>
        {reading && percent == null && <Text style={s.muted}>Uncalibrated</Text>}
      </View>
    </View>
  );
}

function Device({ status, online }) {
  const [open, setOpen] = useState(false);
  const issue = !status.database || !status.broker;
  return (
    <View style={s.device}>
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)} style={s.group}>
        <Cpu size={23} color="#48685b" />
        <View style={s.grow}>
          <Text style={s.deviceName}>{status.device_id}</Text>
          <Text style={s.muted}>{status.source === 'simulator' ? 'Simulator' : 'Hardware'}</Text>
        </View>
        <Text style={s.muted}>{!online ? 'Unknown' : status.device ? 'Online' : 'Offline'}</Text>
        <ChevronDown size={18} color="#48685b" style={open && s.flip} />
      </Pressable>
      {online && (open || issue) && (
        <Text style={[s.info, issue && s.brown]}>
          MQTT broker {status.broker ? 'connected' : 'offline'} · Database {status.database ? 'online' : 'offline'}
        </Text>
      )}
      {open && !online && <Text style={s.info}>Waiting for the stream to reconnect.</Text>}
    </View>
  );
}
