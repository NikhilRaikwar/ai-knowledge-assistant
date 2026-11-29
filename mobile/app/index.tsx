import { LinearGradient } from "expo-linear-gradient";
import { router } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Robot } from "@/components/Robot";
import { colors } from "@/src/theme";

export default function WelcomeScreen() {
  const insets = useSafeAreaInsets();
  return (
    <LinearGradient colors={[colors.welcomeTop, "#24115F", colors.welcomeBottom]} style={styles.screen}>
      <View style={[styles.content, { paddingTop: insets.top + 72 }]}>
        <View style={styles.glow}>
          <Robot size={112} glow />
        </View>
        <Text style={styles.title}>AI Knowledge{"\n"}Assistant</Text>
        <Text style={styles.subtitle}>Upload your documents, ask questions, and get AI answers instantly.</Text>
      </View>
      <View style={styles.waves} pointerEvents="none">
        <View style={styles.waveA} />
        <View style={styles.waveB} />
      </View>
      <Pressable
        style={[styles.button, { marginBottom: Math.max(insets.bottom, 24) }]}
        onPress={() => router.replace("/home")}
        accessibilityRole="button"
      >
        <Text style={styles.buttonText}>Get Started  →</Text>
      </Pressable>
    </LinearGradient>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, overflow: "hidden" },
  content: { flex: 1, alignItems: "center", paddingHorizontal: 32 },
  glow: {
    width: 150,
    height: 150,
    borderRadius: 75,
    backgroundColor: "rgba(124,92,255,0.28)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 28,
  },
  title: { color: "#FFFFFF", fontSize: 34, fontWeight: "800", textAlign: "center", lineHeight: 40 },
  subtitle: {
    color: "rgba(255,255,255,0.78)",
    fontSize: 16,
    lineHeight: 23,
    textAlign: "center",
    marginTop: 14,
    maxWidth: 280,
  },
  waves: { position: "absolute", left: 0, right: 0, bottom: 0, height: 180, overflow: "hidden" },
  waveA: {
    position: "absolute",
    left: -40,
    right: -20,
    bottom: -30,
    height: 140,
    borderTopLeftRadius: 180,
    borderTopRightRadius: 220,
    backgroundColor: "rgba(124,92,255,0.45)",
  },
  waveB: {
    position: "absolute",
    left: 40,
    right: -80,
    bottom: -50,
    height: 120,
    borderTopLeftRadius: 200,
    borderTopRightRadius: 160,
    backgroundColor: "rgba(168,120,255,0.35)",
  },
  button: {
    marginHorizontal: 28,
    backgroundColor: colors.primary,
    borderRadius: 28,
    minHeight: 54,
    alignItems: "center",
    justifyContent: "center",
    zIndex: 2,
  },
  buttonText: { color: "#FFFFFF", fontSize: 17, fontWeight: "700" },
});
