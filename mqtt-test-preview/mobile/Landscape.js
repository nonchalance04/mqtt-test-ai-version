import Svg, { Circle, Defs, G, LinearGradient, Path, Rect, Stop } from 'react-native-svg';

// Decorative background for the air readings.
export default function Landscape() {
  return (
    <Svg width="100%" height="100%" viewBox="0 0 360 180" preserveAspectRatio="xMaxYMax slice">
      <Defs>
        <LinearGradient id="sky" x1="0%" y1="10%" x2="100%" y2="55%">
          <Stop offset="0" stopColor="#103c36" />
          <Stop offset="1" stopColor="#398974" />
        </LinearGradient>
        <LinearGradient id="shade" x1="0%" y1="0%" x2="75%" y2="0%">
          <Stop offset="0" stopColor="#103c36" />
          <Stop offset="52%" stopColor="#103c36" stopOpacity={0.87} />
          <Stop offset="1" stopColor="#103c36" stopOpacity="0" />
        </LinearGradient>
      </Defs>
      <Rect width="360" height="180" fill="url(#sky)" />
      <Circle cx="285" cy="67" r="53" fill="#ffee9d" opacity={0.07} />
      <Circle cx="285" cy="67" r="38" fill="#ffee9d" opacity={0.12} />
      <Circle cx="285" cy="67" r="26" fill="#ffe294" />
      <Path d="M207 48q6 0 8 5q2-6 9-7 M229 36q4 0 6 4q2-5 7-5" stroke="#c6e8ca" strokeWidth="1.6" strokeLinecap="round" fill="none" />
      <Path d="M0 120Q100 55 190 95T360 56V180H0Z" fill="#83b87e" />
      <Path d="M0 133Q158 45 280 113L360 146V180H0Z" fill="#509b72" />
      <Path d="M80 180Q185 111 360 84V180Z" fill="#b7ce77" />
      <Path d="M155 180Q230 114 360 86Q255 114 215 180 M245 180Q268 125 360 94Q302 121 292 180 M310 180Q313 129 360 103Q334 132 338 180" fill="#79ad61" />
      <G fill="#185944">
        <Path d="M314 105Q303 93 314 54Q325 90 314 105 M328 102Q319 93 328 67Q337 91 328 102 M302 106Q295 99 302 79Q309 99 302 106" />
        <Path d="M0 135Q179 94 360 167V180H0Z" />
      </G>
      <Path d="M103 180Q177 115 360 165V180Z" fill="#23725a" />
      <Path d="M166 180Q239 132 360 166Q252 144 218 180 M247 180Q281 147 360 168Q302 156 282 180 M300 180Q321 160 360 171L360 180Z" fill="#36906c" />
      <Rect width="360" height="180" fill="url(#shade)" />
    </Svg>
  );
}
