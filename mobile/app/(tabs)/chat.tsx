import { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { ChatMessage } from "@/components/ChatMessage";
import { sendMessage } from "@/src/api";
import { colors } from "@/src/theme";
import type { ChatMessage as ChatMessageData } from "@/src/types";

const SUGGESTIONS = [
  "What is our company's annual leave policy?",
  "Create a task to review the annual leave policy tomorrow.",
  "What is the current date and time?",
];

export default function ChatScreen() {
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listRef = useRef<FlatList<ChatMessageData>>(null);

  useEffect(() => {
    if (messages.length === 0) return;
    const frame = requestAnimationFrame(() => listRef.current?.scrollToEnd({ animated: true }));
    return () => cancelAnimationFrame(frame);
  }, [messages, sending]);

  async function ask(text: string) {
    const message = text.trim();
    if (!message || sending) return;
    setDraft("");
    setError(null);
    setSending(true);
    setMessages((current) => [...current, { id: `${Date.now()}-user`, role: "user", text: message }]);
    try {
      const response = await sendMessage(message);
      setMessages((current) => [
        ...current,
        {
          id: `${Date.now()}-assistant`,
          role: "assistant",
          text: response.answer,
          route: response.route,
          reason: response.reason,
          sources: response.sources,
          toolCalls: response.tool_calls,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The assistant could not answer");
    } finally {
      setSending(false);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
      keyboardVerticalOffset={88}
    >
      <FlatList
        ref={listRef}
        data={messages}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        keyboardShouldPersistTaps="handled"
        ListEmptyComponent={
          <View style={styles.empty}>
            <Text style={styles.emptyTitle}>Ask about a document, or run a tool</Text>
            <Text style={styles.emptyBody}>The badge under each answer shows whether the agent searched documents, called a tool, or replied directly.</Text>
            {SUGGESTIONS.map((suggestion) => (
              <Pressable key={suggestion} style={styles.chip} onPress={() => void ask(suggestion)}>
                <Text style={styles.chipText}>{suggestion}</Text>
              </Pressable>
            ))}
          </View>
        }
        renderItem={({ item }) => <ChatMessage message={item} />}
        ListFooterComponent={
          sending ? (
            <View style={styles.pending}>
              <ActivityIndicator color={colors.primary} />
              <Text style={styles.pendingText}>Thinking…</Text>
            </View>
          ) : undefined
        }
      />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <View style={styles.composer}>
        <TextInput
          style={styles.input}
          value={draft}
          onChangeText={setDraft}
          placeholder="Ask a question"
          placeholderTextColor={colors.muted}
          editable={!sending}
          multiline
          onSubmitEditing={() => void ask(draft)}
        />
        <Pressable
          style={[styles.send, (!draft.trim() || sending) && styles.sendDisabled]}
          onPress={() => void ask(draft)}
          disabled={!draft.trim() || sending}
          accessibilityRole="button"
          accessibilityLabel="Send"
        >
          <Text style={styles.sendText}>Send</Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  list: { padding: 16, flexGrow: 1 },
  empty: { gap: 10, paddingTop: 8 },
  emptyTitle: { color: colors.ink, fontSize: 18, fontWeight: "700" },
  emptyBody: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  chip: {
    backgroundColor: colors.card,
    borderColor: colors.line,
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  chipText: { color: colors.ink, fontSize: 14, lineHeight: 20 },
  pending: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 },
  pendingText: { color: colors.muted, fontSize: 14 },
  error: { color: colors.danger, paddingHorizontal: 16, paddingBottom: 4, fontSize: 14 },
  composer: {
    flexDirection: "row",
    gap: 8,
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    backgroundColor: colors.card,
    alignItems: "flex-end",
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 120,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 16,
    color: colors.ink,
    backgroundColor: colors.background,
  },
  send: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    minHeight: 44,
    paddingHorizontal: 16,
    alignItems: "center",
    justifyContent: "center",
  },
  sendDisabled: { opacity: 0.45 },
  sendText: { color: "#FFFFFF", fontWeight: "700", fontSize: 16 },
});
