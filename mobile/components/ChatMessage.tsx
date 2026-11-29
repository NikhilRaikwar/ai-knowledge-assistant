import { Ionicons } from "@expo/vector-icons";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { Robot } from "@/components/Robot";
import { clockParts, displayAnswer, formatDueDate } from "@/src/format";
import { colors } from "@/src/theme";
import type { ChatMessage as ChatMessageData, ToolCall } from "@/src/types";

export function ChatMessage({ message }: { message: ChatMessageData }) {
  const [liked, setLiked] = useState<"up" | "down" | null>(null);
  const [openSource, setOpenSource] = useState(false);

  if (message.role === "user") {
    return (
      <View style={styles.userRow}>
        <View style={styles.userBubble}>
          <Text style={styles.userText}>{message.text}</Text>
        </View>
      </View>
    );
  }

  const task = message.toolCalls?.find((call) => call.name === "create_task");
  const clock = message.toolCalls?.find((call) => call.name === "get_current_datetime");
  const source = message.sources?.[0];

  return (
    <View style={styles.assistantRow}>
      <Robot size={34} />
      <View style={styles.assistantBody}>
        {task ? <TaskCard call={task} /> : null}
        {!task && clock ? <ClockCard call={clock} /> : null}
        {!task && !clock ? <Text style={styles.answer}>{displayAnswer(message.text)}</Text> : null}
        {source ? (
          <Pressable style={styles.source} onPress={() => setOpenSource((value) => !value)}>
            <Text style={styles.sourceLabel}>Source</Text>
            <View style={styles.sourceRow}>
              <Ionicons name="document-text" size={16} color={colors.primary} />
              <View style={{ flex: 1 }}>
                <Text style={styles.sourceFile}>{source.filename}</Text>
                <Text style={styles.sourcePage}>Page {source.page}</Text>
              </View>
            </View>
            {openSource ? <Text style={styles.snippet}>{source.snippet}</Text> : null}
          </Pressable>
        ) : null}
        {!task && !clock ? (
          <View style={styles.reactions}>
            <Pressable onPress={() => setLiked((value) => (value === "up" ? null : "up"))} hitSlop={8}>
              <Ionicons name={liked === "up" ? "thumbs-up" : "thumbs-up-outline"} size={18} color={liked === "up" ? colors.primary : colors.muted} />
            </Pressable>
            <Pressable onPress={() => setLiked((value) => (value === "down" ? null : "down"))} hitSlop={8}>
              <Ionicons name={liked === "down" ? "thumbs-down" : "thumbs-down-outline"} size={18} color={liked === "down" ? colors.primary : colors.muted} />
            </Pressable>
          </View>
        ) : null}
      </View>
    </View>
  );
}

function TaskCard({ call }: { call: ToolCall }) {
  const result = (call.result ?? {}) as Record<string, unknown>;
  const title = String(result.title ?? call.args.title ?? "Task");
  const due = formatDueDate(typeof result.due_date === "string" ? result.due_date : null);
  return (
    <View style={styles.taskCard}>
      <View style={styles.taskTitleRow}>
        <Ionicons name="checkmark-circle" size={18} color={colors.success} />
        <Text style={styles.taskHeading}>Task Created Successfully!</Text>
      </View>
      <Row icon="document-text-outline" label="Title" value={title} />
      <Row icon="calendar-outline" label="Due Date" value={due} />
      <Row icon="ellipse-outline" label="Status" value="To Do" />
    </View>
  );
}

function ClockCard({ call }: { call: ToolCall }) {
  const result = (call.result ?? {}) as Record<string, unknown>;
  const parts = clockParts(result);
  return (
    <View style={styles.clockCard}>
      <View style={styles.taskTitleRow}>
        <Ionicons name="time-outline" size={18} color={colors.primary} />
        <Text style={styles.clockHeading}>Current Date and Time</Text>
      </View>
      <Row icon="calendar-outline" label="Date" value={parts.date} />
      <Row icon="time-outline" label="Time" value={parts.time} />
    </View>
  );
}

function Row({ icon, label, value }: { icon: keyof typeof Ionicons.glyphMap; label: string; value: string }) {
  return (
    <View style={styles.metaRow}>
      <Ionicons name={icon} size={16} color={colors.muted} />
      <Text style={styles.metaLabel}>{label}:</Text>
      <Text style={styles.metaValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  userRow: { alignItems: "flex-end", marginBottom: 14, paddingLeft: 48 },
  userBubble: {
    maxWidth: "100%",
    backgroundColor: colors.userBubble,
    borderRadius: 18,
    borderBottomRightRadius: 6,
    paddingHorizontal: 14,
    paddingVertical: 12,
  },
  userText: { color: "#FFFFFF", fontSize: 15, lineHeight: 21 },
  assistantRow: { flexDirection: "row", alignItems: "flex-start", gap: 8, marginBottom: 16 },
  assistantBody: { flex: 1, gap: 8 },
  answer: { color: colors.ink, fontSize: 15, lineHeight: 22 },
  source: {
    alignSelf: "flex-start",
    backgroundColor: "#F3EEFF",
    borderRadius: 14,
    paddingHorizontal: 12,
    paddingVertical: 10,
    gap: 4,
    maxWidth: "100%",
  },
  sourceLabel: { color: colors.muted, fontSize: 12 },
  sourceRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  sourceFile: { color: colors.primary, fontWeight: "700", fontSize: 14 },
  sourcePage: { color: colors.muted, fontSize: 12 },
  snippet: { color: colors.ink, fontSize: 13, lineHeight: 18, marginTop: 4 },
  reactions: { flexDirection: "row", gap: 14, marginTop: 2 },
  taskCard: {
    backgroundColor: colors.successBg,
    borderRadius: 16,
    padding: 12,
    gap: 8,
    borderWidth: 1,
    borderColor: "#D7F3E4",
  },
  clockCard: {
    backgroundColor: colors.card,
    borderRadius: 16,
    padding: 12,
    gap: 8,
    borderWidth: 1,
    borderColor: colors.line,
  },
  taskTitleRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  taskHeading: { color: colors.success, fontWeight: "700", fontSize: 15 },
  clockHeading: { color: colors.ink, fontWeight: "700", fontSize: 15 },
  metaRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  metaLabel: { color: colors.muted, fontSize: 13 },
  metaValue: { color: colors.ink, fontSize: 14, fontWeight: "600", flex: 1 },
});
