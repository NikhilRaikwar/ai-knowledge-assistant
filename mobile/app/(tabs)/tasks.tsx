import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";

import { listTasks } from "@/src/api";
import { formatDueDate, formatTimestamp } from "@/src/format";
import { colors } from "@/src/theme";
import type { TaskInfo } from "@/src/types";

export default function TasksScreen() {
  const [tasks, setTasks] = useState<TaskInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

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

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => void refresh()} tintColor={colors.primary} />}
    >
      <Text style={styles.lead}>Tasks created through the chat are stored by the MCP server.</Text>
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {tasks.length === 0 && !error ? (
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>No tasks yet</Text>
          <Text style={styles.emptyBody}>In Chat, ask: Create a task to review the annual leave policy tomorrow.</Text>
        </View>
      ) : null}
      {tasks.map((task) => (
        <View key={task.id} style={styles.card}>
          <View style={styles.titleRow}>
            <Ionicons name="checkbox-outline" size={20} color={colors.primary} />
            <Text style={styles.title}>{task.title}</Text>
          </View>
          {task.description ? <Text style={styles.description}>{task.description}</Text> : null}
          <Text style={styles.meta}>Due {formatDueDate(task.due_date)}</Text>
          <Text style={styles.meta}>
            #{task.id} · created {formatTimestamp(task.created_at)}
          </Text>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: 16, gap: 12, paddingBottom: 32 },
  lead: { color: colors.ink, fontSize: 16, lineHeight: 22 },
  error: { color: colors.danger, fontSize: 14 },
  empty: {
    backgroundColor: colors.card,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 4,
  },
  emptyTitle: { color: colors.ink, fontSize: 16, fontWeight: "700" },
  emptyBody: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  card: {
    backgroundColor: colors.card,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 14,
    gap: 4,
  },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  title: { color: colors.ink, fontSize: 16, fontWeight: "700", flex: 1 },
  description: { color: colors.ink, fontSize: 14, lineHeight: 20 },
  meta: { color: colors.muted, fontSize: 13 },
});
