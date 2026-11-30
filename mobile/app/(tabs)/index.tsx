import Ionicons from "@expo/vector-icons/Ionicons";
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useRef, useState } from "react";
import type { ComponentRef } from "react";
import { ActivityIndicator, FlatList, Keyboard, Platform, ScrollView, StyleSheet, TextInput, View } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useReducedMotion } from "react-native-reanimated";

import { AssistantHome, openUpload, prompts } from "@/components/AssistantHome";
import { ChatMessage } from "@/components/ChatMessage";
import { Entrance, successFeedback, Touch } from "@/components/Motion";
import { AppBar, Button, Copy, Input, Notice, Rail, Screen } from "@/components/ui";
import { sendMessage } from "@/src/api";
import { colors, radius, space } from "@/src/theme";
import type { ChatMessage as Message } from "@/src/types";

export default function AssistantScreen() {
  const { compose } = useLocalSearchParams<{ compose?: string }>();
  const [messages, setMessages] = useState<Message[]>([]);
  const [started, setStarted] = useState(false);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sendingRef = useRef(false);
  const focusRequested = useRef(false);
  const serial = useRef(0);
  const input = useRef<ComponentRef<typeof TextInput>>(null);
  const list = useRef<FlatList<Message>>(null);
  const reduced = useReducedMotion();

  function startCompose(value?: string) {
    if (sendingRef.current) return;
    if (value !== undefined) setDraft(value);
    setError(null);
    if (started) input.current?.focus();
    else {
      focusRequested.current = true;
      setStarted(true);
    }
  }

  useEffect(() => {
    if (compose !== "task" && compose !== "question") return;
    setStarted(true);
    if (!sendingRef.current) {
      if (compose === "task") setDraft((current) => current || "Create a task to ");
      if (input.current) input.current.focus();
      else focusRequested.current = true;
    }
    router.setParams({ compose: "" });
  }, [compose]);

  useEffect(() => {
    if (!started || !focusRequested.current) return;
    focusRequested.current = false;
    input.current?.focus();
  }, [started]);

  function scroll() { if (messages.length) list.current?.scrollToEnd({ animated: !reduced }); }

  async function ask(value: string) {
    const message = value.trim();
    if (!message || sendingRef.current) return;
    Keyboard.dismiss();
    const id = String(++serial.current);
    sendingRef.current = true;
    setStarted(true);
    setSending(true);
    setError(null);
    setDraft("");
    setMessages((current) => [...current, { id, role: "user", text: message, timestamp: Date.now() }]);
    try {
      const reply = await sendMessage(message);
      setMessages((current) => [...current, {
        id: id + "-reply", role: "assistant", text: reply.answer, route: reply.route, reason: reply.reason,
        sources: reply.sources, toolCalls: reply.tool_calls, timestamp: Date.now(),
      }]);
      if (reply.tool_calls.some(({ name, result }) => name === "create_task" && result && typeof result === "object" && "status" in result && result.status === "created")) successFeedback();
    } catch (err) {
      setMessages((current) => current.filter((entry) => entry.id !== id));
      setDraft(message);
      setError(err instanceof Error ? err.message : "The Assistant couldn’t respond.");
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  function newConversation() {
    if (sendingRef.current) return;
    setMessages([]);
    setDraft("");
    startCompose();
  }

  return <Screen>
    <AppBar compact={started} leading={started ? <Button label="Back to Assistant home" icon="chevron-back-outline" iconOnly secondary onPress={() => { Keyboard.dismiss(); setStarted(false); }} style={styles.round} /> : undefined}
      trailing={<Button label={started ? "New conversation" : "Start a conversation"} icon="add-outline" iconOnly secondary disabled={sending} onPress={newConversation} style={styles.round} />} />
    {!started ? <ScrollView showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled">
      <AssistantHome onCompose={startCompose} onClock={() => void ask(prompts.clock)} />
    </ScrollView> : <KeyboardAvoidingView style={styles.flex} behavior="padding" automaticOffset enabled={Platform.OS !== "web"}>
      <FlatList ref={list} data={messages} keyExtractor={(message) => message.id} style={styles.flex} contentContainerStyle={styles.thread}
        onLayout={scroll} onContentSizeChange={scroll} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" keyboardDismissMode={Platform.OS === "ios" ? "interactive" : "on-drag"}
        ListEmptyComponent={<Rail style={styles.empty}>
          <Copy variant="heading" heading>Ask Folio</Copy>
          <Copy muted>Ask about a document, create a task, or check the time.</Copy>
          <Button secondary label="Ask about annual leave" icon="document-text-outline" onPress={() => startCompose(prompts.policy)} />
          <Button secondary label="Create a task" icon="calendar-outline" onPress={() => startCompose(prompts.task)} />
          <Button secondary label="Check the current time" icon="time-outline" onPress={() => startCompose(prompts.clock)} />
        </Rail>}
        renderItem={({ item }) => <Rail style={styles.message}><Entrance><ChatMessage message={item} /></Entrance></Rail>}
        ListFooterComponent={sending ? <Rail><View accessibilityLiveRegion="polite" style={styles.pending}><ActivityIndicator color={colors.green} /><Copy variant="small" muted>Folio is working on your request…</Copy></View></Rail> : undefined}
      />
      <View style={styles.composerOuter}><Rail style={styles.composerRail}>
        {error ? <Notice title="Message couldn’t be completed" message={error + " Your draft is still here."} /> : null}
        {!sending && messages.at(-1)?.role === "assistant" && messages.at(-1)?.sources?.length ? <View style={styles.context}>
          <Button secondary label="Create a task" icon="calendar-outline" onPress={() => startCompose("Create a task to review " + messages.at(-1)?.sources?.[0].filename + " tomorrow.")} style={styles.contextButton} />
          <Button secondary label="Ask another question" icon="chatbubble-outline" onPress={() => startCompose()} style={styles.contextButton} />
        </View> : null}
        <View style={styles.composer}>
          <Touch accessibilityRole="button" accessibilityLabel="Upload a document" onPress={() => { Keyboard.dismiss(); openUpload(); }} style={styles.add}><Ionicons name="add-outline" size={24} color={colors.primaryInk} /></Touch>
          <Input ref={input} accessibilityLabel="Message" placeholder="Ask anything…" value={draft} onChangeText={setDraft} editable={!sending} multiline maxLength={4000} style={styles.input} />
          <Button label="Send message" icon="arrow-up-outline" iconOnly disabled={!draft.trim() || sending} onPress={() => void ask(draft)} style={styles.round} />
        </View>
      </Rail></View>
    </KeyboardAvoidingView>}
  </Screen>;
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  round: { borderRadius: radius.pill },
  thread: { flexGrow: 1, paddingVertical: space.lg, borderTopWidth: 1, borderTopColor: colors.border },
  empty: { gap: space.sm },
  message: { paddingBottom: space.lg },
  pending: { flexDirection: "row", alignItems: "center", gap: space.sm, paddingVertical: space.sm },
  composerOuter: { backgroundColor: colors.background },
  composerRail: { gap: space.sm, paddingVertical: space.sm },
  context: { flexDirection: "row", gap: space.sm },
  contextButton: { flex: 1, minWidth: 0, paddingHorizontal: space.sm },
  composer: { flexDirection: "row", alignItems: "flex-end", padding: space.xs, gap: space.xs, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, borderRadius: radius.xl },
  input: { flex: 1, minWidth: 0, maxHeight: 116, textAlignVertical: "center" },
  add: { width: 44, height: 44, borderRadius: radius.pill, backgroundColor: colors.secondarySurface, alignItems: "center", justifyContent: "center" },
});
