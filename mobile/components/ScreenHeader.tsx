import { Ionicons } from "@expo/vector-icons";
import { router } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { Robot } from "@/components/Robot";
import { colors } from "@/src/theme";

export function ScreenHeader({
  title,
  subtitle,
  onBack,
  robot = false,
}: {
  title: string;
  subtitle?: string;
  onBack?: () => void;
  robot?: boolean;
}) {
  return (
    <View style={styles.row}>
      <Pressable
        onPress={onBack ?? (() => router.back())}
        hitSlop={12}
        accessibilityRole="button"
        accessibilityLabel="Back"
        style={styles.back}
      >
        <Ionicons name="chevron-back" size={26} color={colors.ink} />
      </Pressable>
      <View style={styles.center}>
        {robot ? <Robot size={36} /> : null}
        <View>
          <Text style={styles.title}>{title}</Text>
          {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
        </View>
      </View>
      <View style={styles.back} />
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 8,
    paddingBottom: 8,
  },
  back: { width: 40, height: 40, alignItems: "center", justifyContent: "center" },
  center: { flex: 1, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 },
  title: { color: colors.ink, fontSize: 17, fontWeight: "700", textAlign: "center" },
  subtitle: { color: colors.muted, fontSize: 12, textAlign: "center" },
});
