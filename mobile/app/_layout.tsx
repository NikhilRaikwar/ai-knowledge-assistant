import { DMSans_400Regular } from "@expo-google-fonts/dm-sans/400Regular";
import { DMSans_500Medium } from "@expo-google-fonts/dm-sans/500Medium";
import { DMSans_700Bold } from "@expo-google-fonts/dm-sans/700Bold";
import { Fraunces_700Bold } from "@expo-google-fonts/fraunces/700Bold";
import { Lora_400Regular } from "@expo-google-fonts/lora/400Regular";
import { Lora_700Bold } from "@expo-google-fonts/lora/700Bold";
import { useFonts } from "expo-font";
import { DefaultTheme, Stack, ThemeProvider } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";
import { KeyboardProvider } from "react-native-keyboard-controller";
import "react-native-reanimated";

import { colors } from "@/src/theme";

export { ErrorBoundary } from "expo-router";
void SplashScreen.preventAutoHideAsync().catch(() => undefined);
const theme = { ...DefaultTheme, colors: { ...DefaultTheme.colors, primary: colors.primaryInk, background: colors.background, card: colors.surface, text: colors.ink, border: colors.border } };

export default function RootLayout() {
  const [loaded, error] = useFonts({ DMSans_400Regular, DMSans_500Medium, DMSans_700Bold, Fraunces_700Bold, Lora_400Regular, Lora_700Bold });
  useEffect(() => {
    if (loaded || error) void SplashScreen.hideAsync().catch(() => undefined);
  }, [loaded, error]);
  if (!loaded && !error) return null;

  return <KeyboardProvider>
    <ThemeProvider value={theme}>
      <StatusBar style="dark" />
      <Stack screenOptions={{ contentStyle: { backgroundColor: colors.background } }}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      </Stack>
    </ThemeProvider>
  </KeyboardProvider>;
}
