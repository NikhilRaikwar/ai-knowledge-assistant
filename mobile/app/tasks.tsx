import { Ionicons } from "@expo/vector-icons";
import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ScreenHeader } from "@/components/ScreenHeader";
import { listTasks } from "@/src/api";
import { formatDueDate, formatTimestamp } from "@/src/format";
import { colors } from "@/src/theme";
import type { TaskInfo } from "@/src/types";

export default function TasksScreen() {
  const insets = useSafeAreaInsets();
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setTasks(await listTasks());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load tasks");
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  return (
    <View style={[styles.screen, { paddingTop: insets.top + 8 }]}>
      <ScreenHeader title="My Tasks" onBack={() => router.replace("/home")} />
      <ScrollView contentContainerStyle={[styles.content, { paddingBottom: insets.bottom + 24 }]}>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {tasks.length === 0 && !error ? (
          <Text style={styles.empty}>No tasks yet. Ask the assistant to create one.</Text>
        ) : null}
        {tasks.map((task) => (
          <View key={task.id} style={styles.card}>
            <View style={styles.titleRow}>
              <Ionicons name="checkmark-circle" size={18} color={colors.success} />
              <Text style={styles.title}>{task.title}</Text>
            </View>
            {task.description ? <Text style={styles.description}>{task.description}</Text> : null}
            <Meta icon="calendar-outline" label="Due Date" value={formatDueDate(task.due_date)} />
            <Meta icon="ellipse-outline" label="Status" value="To Do" />
            <Text style={styles.created}>#{task.id} · {formatTimestamp(task.created_at)}</Text>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

function Meta({ icon, label, value }: { icon: keyof typeof Ionicons.glyphMap; label: string; value: string }) {
  return (
    <View style={styles.meta}>
      <Ionicons name={icon} size={15} color={colors.muted} />
      <Text style={styles.metaLabel}>{label}:</Text>
      <Text style={styles.metaValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 18, gap: 12 },
  error: { color: colors.danger },
  empty: { color: colors.muted, fontSize: 15 },
  card: {
    backgroundColor: colors.successBg,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#D7F3E4",
    padding: 14,
    gap: 6,
  },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  title: { color: colors.ink, fontSize: 16, fontWeight: "800", flex: 1 },
  description: { color: colors.ink, fontSize: 14 },
  meta: { flexDirection: "row", alignItems: "center", gap: 6 },
  metaLabel: { color: colors.muted, fontSize: 13 },
  metaValue: { color: colors.ink, fontWeight: "700", fontSize: 14 },
  created: { color: colors.muted, fontSize: 12, marginTop: 4 },
});
