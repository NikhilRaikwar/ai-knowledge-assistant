import Ionicons from "@expo/vector-icons/Ionicons";
import { Tabs } from "expo-router";
import { StyleSheet } from "react-native";
import Animated, { useAnimatedStyle, useReducedMotion, withTiming } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import type { IconName } from "@/components/ui";
import { colors, contentWidth, fonts, radius } from "@/src/theme";

export const unstable_settings = { anchor: "index" };

function TabIcon({ focused, icon }: { focused: boolean; icon: IconName }) {
  const reduced = useReducedMotion();
  const active = useAnimatedStyle(() => ({
    opacity: withTiming(focused ? 1 : 0, { duration: reduced ? 0 : 180 }),
    transform: [{ scaleX: withTiming(focused ? 1 : .75, { duration: reduced ? 0 : 180 }) }],
  }), [focused, reduced]);
  return <Animated.View style={styles.icon}>
    <Animated.View style={[styles.highlight, active]} />
    <Ionicons aria-hidden name={icon} color={focused ? colors.primaryInk : colors.muted} size={23} />
  </Animated.View>;
}

export default function TabLayout() {
  const { bottom } = useSafeAreaInsets();
  return <Tabs backBehavior="initialRoute" screenOptions={{
    headerShown: false, tabBarHideOnKeyboard: true,
    tabBarActiveTintColor: colors.primaryInk, tabBarInactiveTintColor: colors.muted,
    tabBarLabelPosition: "below-icon", tabBarLabelStyle: styles.label, tabBarIconStyle: styles.iconSlot,
    tabBarStyle: [styles.bar, { height: 65 + bottom }],
    sceneStyle: { backgroundColor: colors.background },
  }}>
    <Tabs.Screen name="library" options={{ title: "Library", tabBarAccessibilityLabel: "Library", tabBarIcon: ({ focused }) => <TabIcon focused={focused} icon="folder-open-outline" /> }} />
    <Tabs.Screen name="index" options={{ title: "Assistant", tabBarAccessibilityLabel: "Assistant", tabBarIcon: ({ focused }) => <TabIcon focused={focused} icon="sparkles-outline" /> }} />
    <Tabs.Screen name="tasks" options={{ title: "Tasks", tabBarAccessibilityLabel: "Tasks", tabBarIcon: ({ focused }) => <TabIcon focused={focused} icon="calendar-outline" /> }} />
    <Tabs.Screen name="chat" options={{ href: null }} />
  </Tabs>;
}

const styles = StyleSheet.create({
  bar: { alignSelf: "center", width: "100%", maxWidth: contentWidth, borderTopColor: colors.border, backgroundColor: colors.surface, paddingTop: 4 },
  label: { fontFamily: fonts.bold, fontSize: 12, marginTop: 2, marginBottom: 2 },
  iconSlot: { width: 68, height: 32 },
  icon: { width: 68, height: 31, alignItems: "center", justifyContent: "center" },
  highlight: { ...StyleSheet.absoluteFill, borderRadius: radius.pill, backgroundColor: colors.lime },
});
