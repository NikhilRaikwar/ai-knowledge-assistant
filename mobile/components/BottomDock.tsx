import { Ionicons } from "@expo/vector-icons";
import { router } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { colors } from "@/src/theme";

const items = [
  { key: "home", label: "Home", icon: "home", href: "/home" },
  { key: "chat", label: "Chat", icon: "chatbubble-ellipses-outline", href: "/chat" },
  { key: "documents", label: "Documents", icon: "folder-outline", href: "/documents" },
  { key: "tasks", label: "Tasks", icon: "checkbox-outline", href: "/tasks" },
] as const;

export function BottomDock({ active = "home" }: { active?: (typeof items)[number]["key"] }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.bar, { paddingBottom: Math.max(insets.bottom, 10) }]}>
      {items.map((item) => {
        const selected = item.key === active;
        return (
          <Pressable
            key={item.key}
            style={styles.item}
            onPress={() => {
              if (!selected) router.push(item.href);
            }}
            accessibilityRole="button"
            accessibilityLabel={item.label}
          >
            <Ionicons name={item.icon} size={22} color={selected ? colors.primary : "#B0AEC4"} />
            <Text style={[styles.label, selected && styles.labelOn]}>{item.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: "row",
    backgroundColor: colors.card,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    paddingTop: 8,
  },
  item: { flex: 1, alignItems: "center", gap: 2 },
  label: { fontSize: 11, color: "#B0AEC4", fontWeight: "600" },
  labelOn: { color: colors.primary },
});
