import 'expo-dev-client';
import { registerRootComponent } from 'expo';
import App from './App';
import Practice from './Practice';

registerRootComponent(process.env.EXPO_PUBLIC_LEARN === '1' ? Practice : App);
