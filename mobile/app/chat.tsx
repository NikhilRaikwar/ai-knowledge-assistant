import { Ionicons } from "@expo/vector-icons";
import { router, useLocalSearchParams } from "expo-router";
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
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ChatMessage } from "@/components/ChatMessage";
import { Robot } from "@/components/Robot";
import { ScreenHeader } from "@/components/ScreenHeader";
import { sendMessage } from "@/src/api";
import { colors } from "@/src/theme";
import type { ChatMessage as ChatMessageData } from "@/src/types";

const SUGGESTIONS = [
  { label: "Ask about a document", icon: "document-text-outline" as const, text: "What is our company's annual leave policy?" },
  { label: "Create a task", icon: "checkmark-circle-outline" as const, text: "Create a task to review the annual leave policy tomorrow." },
  { label: "Get current date & time", icon: "calendar-outline" as const, text: "What is the current date and time?" },
];

export default function ChatScreen() {
  const insets = useSafeAreaInsets();
  const params = useLocalSearchParams<{ ask?: string }>();
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listRef = useRef<FlatList<ChatMessageData>>(null);
  const asked = useRef<string | null>(null);

  useEffect(() => {
    if (messages.length === 0) return;
    const frame = requestAnimationFrame(() => listRef.current?.scrollToEnd({ animated: true }));
    return () => cancelAnimationFrame(frame);
  }, [messages, sending]);

  useEffect(() => {
    const prompt = typeof params.ask === "string" ? params.ask : "";
    if (!prompt || asked.current === prompt) return;
    asked.current = prompt;
    void ask(prompt);
  }, [params.ask]);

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
      style={[styles.screen, { paddingTop: insets.top + 6 }]}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScreenHeader title="AI Assistant" subtitle="Your Knowledge Assistant" robot onBack={() => router.replace("/home")} />
      <FlatList
        ref={listRef}
        data={messages}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        keyboardShouldPersistTaps="handled"
        ListEmptyComponent={
          <View style={styles.empty}>
            <Robot size={72} />
            <Text style={styles.emptyTitle}>How can I help you today?</Text>
            {SUGGESTIONS.map((item) => (
              <Pressable key={item.label} style={styles.suggestion} onPress={() => void ask(item.text)}>
                <Ionicons name={item.icon} size={18} color={colors.primary} />
                <Text style={styles.suggestionText}>{item.label}</Text>
                <Ionicons name="chevron-forward" size={16} color={colors.muted} />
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
      <View style={[styles.composer, { paddingBottom: Math.max(insets.bottom, 12) }]}>
        <Pressable style={styles.plus} onPress={() => router.push("/upload")} accessibilityLabel="Upload a document">
          <Ionicons name="add" size={22} color={colors.ink} />
        </Pressable>
        <TextInput
          style={styles.input}
          value={draft}
          onChangeText={setDraft}
          placeholder="Ask a question..."
          placeholderTextColor={colors.muted}
          editable={!sending}
        />
        <Pressable
          style={[styles.send, (!draft.trim() || sending) && styles.sendOff]}
          onPress={() => void ask(draft)}
          disabled={!draft.trim() || sending}
          accessibilityLabel="Send"
        >
          <Ionicons name="arrow-up" size={18} color="#FFFFFF" />
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  list: { paddingHorizontal: 16, paddingBottom: 12, flexGrow: 1 },
  empty: { alignItems: "center", paddingTop: 36, gap: 12 },
  emptyTitle: { color: colors.ink, fontSize: 22, fontWeight: "800", marginBottom: 8 },
  suggestion: {
    alignSelf: "stretch",
    backgroundColor: colors.card,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    paddingHorizontal: 14,
    paddingVertical: 14,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  suggestionText: { flex: 1, color: colors.ink, fontSize: 15, fontWeight: "600" },
  pending: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 },
  pendingText: { color: colors.muted },
  error: { color: colors.danger, paddingHorizontal: 16, paddingBottom: 6 },
  composer: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 12,
    paddingTop: 8,
    backgroundColor: colors.bg,
  },
  plus: {
    width: 42,
    height: 42,
    borderRadius: 21,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: "center",
    justifyContent: "center",
  },
  input: {
    flex: 1,
    minHeight: 46,
    borderRadius: 24,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.line,
    paddingHorizontal: 16,
    color: colors.ink,
    fontSize: 15,
  },
  send: {
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
  },
  sendOff: { opacity: 0.45 },
});
