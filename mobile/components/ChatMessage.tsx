import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { formatDueDate } from "@/src/format";
import { colors, routeMeta } from "@/src/theme";
import type { ChatMessage as ChatMessageData, ToolCall } from "@/src/types";

export function ChatMessage({ message }: { message: ChatMessageData }) {
  if (message.role === "user") {
    return (
      <View style={styles.userRow}>
        <View style={styles.userBubble}>
          <Text style={styles.userText}>{message.text}</Text>
        </View>
      </View>
    );
  }

  const route = message.route ? routeMeta[message.route] : null;
  return (
    <View style={styles.assistantRow}>
      <View style={styles.assistantCard}>
        <Text style={styles.answer}>{message.text}</Text>
        {route ? (
          <View style={styles.routeRow}>
            <View style={[styles.badge, { backgroundColor: route.soft }]}>
              <Text style={[styles.badgeText, { color: route.color }]}>{route.label}</Text>
            </View>
            {message.reason ? (
              <Text style={styles.reason} numberOfLines={2}>
                {message.reason}
              </Text>
            ) : null}
          </View>
        ) : null}
        {message.sources?.map((source, index) => (
          <SourceCard key={`${source.filename}-${source.page}-${index}`} source={source} />
        ))}
        {message.toolCalls?.map((call, index) => (
          <ToolCard key={`${call.name}-${index}`} call={call} />
        ))}
      </View>
    </View>
  );
}

function SourceCard({ source }: { source: { filename: string; page: number; snippet: string } }) {
  const [open, setOpen] = useState(false);
  return (
    <Pressable
      onPress={() => setOpen((value) => !value)}
      style={styles.sourceCard}
      accessibilityRole="button"
    >
      <Text style={styles.sourceTitle}>
        {source.filename} · page {source.page}
      </Text>
      <Text style={styles.sourceHint}>{open ? "Hide excerpt" : "Show excerpt"}</Text>
      {open ? <Text style={styles.snippet}>{source.snippet}</Text> : null}
    </Pressable>
  );
}

function ToolCard({ call }: { call: ToolCall }) {
  return (
    <View style={styles.toolCard}>
      <Text style={styles.toolName}>{call.name}</Text>
      <Text style={styles.toolArgs}>{formatArgs(call.args)}</Text>
      <Text style={styles.toolResult}>{summarizeResult(call)}</Text>
    </View>
  );
}

function formatArgs(args: Record<string, unknown>): string {
  const parts = Object.entries(args)
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([key, value]) => `${key}: ${String(value)}`);
  return parts.length ? parts.join("  ·  ") : "No arguments";
}

function summarizeResult(call: ToolCall): string {
  const result = call.result;
  if (!result || typeof result !== "object") return String(result ?? "");
  const record = result as Record<string, unknown>;
  if (typeof record.error === "string") return record.error;
  if (call.name === "get_current_datetime" && typeof record.human === "string") {
    return `${record.human} (${String(record.iso ?? "")})`;
  }
  if (call.name === "create_task" && typeof record.title === "string") {
    const due = typeof record.due_date === "string" ? `, due ${formatDueDate(record.due_date)}` : "";
    return `Task #${String(record.id)}: ${record.title}${due}`;
  }
  if (call.name === "list_tasks" && typeof record.count === "number") {
    return `${record.count} task${record.count === 1 ? "" : "s"}`;
  }
  return JSON.stringify(result);
}

const styles = StyleSheet.create({
  userRow: { alignItems: "flex-end", marginBottom: 12 },
  userBubble: {
    maxWidth: "86%",
    backgroundColor: colors.userBubble,
    borderRadius: 16,
    borderBottomRightRadius: 4,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  userText: { color: "#FFFFFF", fontSize: 16, lineHeight: 22 },
  assistantRow: { alignItems: "flex-start", marginBottom: 12 },
  assistantCard: {
    maxWidth: "94%",
    backgroundColor: colors.card,
    borderRadius: 16,
    borderBottomLeftRadius: 4,
    borderWidth: 1,
    borderColor: colors.line,
    paddingHorizontal: 14,
    paddingVertical: 12,
    gap: 8,
  },
  answer: { color: colors.ink, fontSize: 16, lineHeight: 22 },
  routeRow: { gap: 4 },
  badge: { alignSelf: "flex-start", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3 },
  badgeText: { fontSize: 12, fontWeight: "700", letterSpacing: 0.2 },
  reason: { color: colors.muted, fontSize: 12, lineHeight: 16 },
  sourceCard: {
    backgroundColor: colors.primarySoft,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 2,
  },
  sourceTitle: { color: colors.primary, fontSize: 13, fontWeight: "700" },
  sourceHint: { color: colors.muted, fontSize: 12 },
  snippet: { color: colors.ink, fontSize: 13, lineHeight: 18, marginTop: 4 },
  toolCard: {
    backgroundColor: colors.toolSoft,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 2,
  },
  toolName: { color: colors.tool, fontSize: 13, fontWeight: "700" },
  toolArgs: { color: colors.muted, fontSize: 12 },
  toolResult: { color: colors.ink, fontSize: 14, lineHeight: 19 },
});
