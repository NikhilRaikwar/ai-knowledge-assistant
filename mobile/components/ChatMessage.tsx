import Ionicons from "@expo/vector-icons/Ionicons";
import * as Clipboard from "expo-clipboard";
import { router } from "expo-router";
import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import Animated, { LinearTransition, ReduceMotion, ZoomIn } from "react-native-reanimated";

import { AnswerText } from "@/components/AnswerText";
import { DocumentTypeIcon, FileArt } from "@/components/Artwork";
import { Entrance, Touch } from "@/components/Motion";
import { Badge, BrandMark, Button, Card, Copy, Glyph, Notice, Sheet } from "@/components/ui";
import { formatDueDate, formatTimestamp } from "@/src/format";
import { colors, radius, routeMeta, space } from "@/src/theme";
import type { ChatMessage as Message, Source, ToolCall } from "@/src/types";

type SourceGroup = { filename: string; page: number; excerpts: string[]; references: number };

function groupSources(sources: Source[]): SourceGroup[] {
  const groups = new Map<string, SourceGroup>();
  for (const source of sources) {
    const key = JSON.stringify([source.filename, source.page]);
    let group = groups.get(key);
    if (!group) {
      group = { filename: source.filename, page: source.page, excerpts: [], references: 0 };
      groups.set(key, group);
    }
    group.references++;
    if (source.snippet && !group.excerpts.includes(source.snippet)) group.excerpts.push(source.snippet);
  }
  return [...groups.values()];
}

export function ChatMessage({ message }: { message: Message }) {
  const [source, setSource] = useState<SourceGroup | null>(null);
  const [details, setDetails] = useState(false);
  const [copyState, setCopyState] = useState<"idle" | "done" | "error">("idle");
  const time = message.timestamp ? new Date(message.timestamp).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : null;

  if (message.role === "user") return <View style={styles.userRow}>
    <View style={styles.userBubble}><Copy>{message.text}</Copy>{time ? <Copy muted variant="caption" style={styles.time}>{time}</Copy> : null}</View>
    <Glyph icon="person-outline" tone="neutral" size={32} />
  </View>;

  const routes = message.route && routeMeta[message.route];
  const sources = groupSources(message.sources ?? []);
  const calls = message.toolCalls ?? [];
  const unavailable = message.route === "tool" && !calls.length && /couldn.t reach the tools service/i.test(message.text);
  const showBadge = routes && (message.route !== "rag" || sources.length > 0);
  async function copyAnswer() {
    try { setCopyState(await Clipboard.setStringAsync(message.text) ? "done" : "error"); }
    catch { setCopyState("error"); }
  }

  return <View style={styles.assistant}>
    <View style={styles.response}>
    <BrandMark size={34} />
    <Card elevated style={styles.answerCard}>
      {showBadge ? <Badge icon={routes.icon} tone={routes.tone}>{routes.label}</Badge> : null}
      {unavailable ? <Notice title="Tool service unavailable" message={message.text} /> : <AnswerText text={message.text} />}
      {sources.length > 0 ? <View style={styles.sources}>
        <Copy variant="caption" muted>{(message.sources?.length ?? 0) + ((message.sources?.length ?? 0) === 1 ? " source reference" : " source references")}</Copy>
        {sources.map((item) => <Touch key={JSON.stringify([item.filename, item.page])} accessibilityRole="button"
          accessibilityLabel={"Open source " + item.filename + ", page " + item.page} accessibilityHint="Shows the excerpts returned by the Assistant"
          onPress={() => setSource(item)} style={styles.sourceButton}>
          <DocumentTypeIcon filename={item.filename} size={35} />
          <View style={styles.flex}>
            <Copy variant="label">{item.filename}</Copy>
            <Copy variant="caption" muted>{"Page " + item.page + " · " + item.references + (item.references === 1 ? " reference" : " references")}</Copy>
            {item.excerpts[0] ? <Copy variant="small" muted>{item.excerpts[0].length > 133 ? item.excerpts[0].slice(0, 130).trimEnd() + "…" : item.excerpts[0]}</Copy> : null}
          </View>
          <Ionicons aria-hidden name="chevron-forward" size={17} color={colors.primaryInk} />
        </Touch>)}
      </View> : null}
      <View style={styles.answerMeta}>
        <Touch accessibilityRole="button" accessibilityLabel="Copy answer" style={styles.copy} onPress={() => void copyAnswer()}>
          <Ionicons aria-hidden name={copyState === "done" ? "checkmark-outline" : "copy-outline"} size={16} color={colors.green} />
          <Copy variant="caption" muted>{copyState === "done" ? "Copied" : copyState === "error" ? "Copy failed" : "Copy"}</Copy>
        </Touch>
        {time ? <Copy variant="caption" muted>{time}</Copy> : null}
      </View>
    </Card>
    </View>
    {calls.map((call, index) => <Entrance key={call.name + index} delay={Math.min(index, 3) * 45} style={styles.indented}><ToolResult call={call} supportingClock={call.name === "get_current_datetime" && calls.slice(index + 1).some((next) => next.name === "create_task")} /></Entrance>)}
    {routes ? <Animated.View style={styles.indented} layout={LinearTransition.duration(200).reduceMotion(ReduceMotion.System)}><Card style={styles.detailsCard}>
      <Touch accessibilityRole="button" accessibilityState={{ expanded: details }} onPress={() => setDetails((open) => !open)} style={styles.detailsToggle}>
        <Ionicons aria-hidden name="git-branch-outline" color={colors.primaryInk} size={18} />
        <Copy variant="label" style={styles.flex}>Agent Details</Copy>
        <Ionicons aria-hidden name={details ? "chevron-up" : "chevron-down"} color={colors.muted} size={17} />
      </Touch>
      {details ? <Entrance style={styles.detailsBody}>
        <Copy variant="small">{"Selected route: " + message.route}</Copy>
        {message.reason ? <Copy variant="small" muted>{message.reason}</Copy> : null}
        {calls.map((call, index) => <View style={styles.timeline} key={call.name + index}>
          <Ionicons aria-hidden name={call.result && typeof call.result === "object" && "error" in call.result ? "alert-circle" : "checkmark-circle"} size={19} color={call.result && typeof call.result === "object" && "error" in call.result ? colors.danger : colors.green} />
          <View style={styles.raw}>
          <Copy variant="label">{(index + 1) + ". " + call.name}</Copy>
          <Copy variant="small" muted>{"Arguments: " + JSON.stringify(call.args, null, 2)}</Copy>
          <Copy variant="small" muted>{"Result: " + JSON.stringify(call.result, null, 2)}</Copy>
          </View>
        </View>)}
      </Entrance> : null}
    </Card></Animated.View> : null}
    {source ? <Sheet visible title="Source Details" subtitle="Original reference from your document" icon="book-outline" onClose={() => setSource(null)}>
      <Card style={styles.sheetFile}>
        <DocumentTypeIcon filename={source.filename} size={46} />
        <View style={styles.flex}><Copy variant="label">{source.filename}</Copy><Copy variant="caption" muted>{source.references + (source.references === 1 ? " reference" : " references")}</Copy></View>
        <Badge tone="primary">{"Page " + source.page}</Badge>
      </Card>
      <View style={styles.sheetFile}><Glyph icon="bookmarks-outline" size={36} /><Copy variant="heading" heading>Relevant Excerpt{source.excerpts.length === 1 ? "" : "s"}</Copy></View>
      {source.excerpts.map((value, index) => <Card key={index} style={styles.excerpt}><Copy variant="reading">{highlight(value, message.text)}</Copy></Card>)}
      <Copy muted variant="caption">Extracted text from the cited page</Copy>
    </Sheet> : null}
  </View>;
}

function highlight(excerpt: string, answer: string) {
  const spans = excerpt.match(/[^.!?…]*[.!?…]+|[^.!?…]+$/g) ?? [excerpt];
  return spans.map((span, index) => {
    const sentence = span.trim();
    const matches = sentence.length >= 28 && answer.toLowerCase().includes(sentence.toLowerCase());
    return matches ? <Text key={index} style={styles.highlight}>{span}</Text> : span;
  });
}

function ToolResult({ call, supportingClock }: { call: ToolCall; supportingClock: boolean }) {
  const result = call.result && typeof call.result === "object" ? call.result as Record<string, unknown> : {};
  if (typeof result.error === "string") {
    return <Notice title="Tool couldn’t complete" message={result.error} />;
  }
  if (call.name === "create_task" && result.status === "created" && typeof result.id === "number" && typeof result.title === "string") {
    return <Card style={styles.toolCard}>
      <View style={styles.toolHeader}><Animated.View entering={ZoomIn.duration(520).reduceMotion(ReduceMotion.System)} style={styles.calendar}><FileArt kind="tasks" size={70} /></Animated.View><View style={styles.flex}>
        <Badge icon="checkmark-outline" tone="success">Task created</Badge>
        <Copy variant="label" heading style={styles.taskTitle}>{result.title}</Copy>
      </View></View>
      {typeof result.description === "string" && result.description ? <Copy muted>{result.description}</Copy> : null}
      <View style={styles.toolFacts}>
        <Fact icon="calendar-outline" label="Due date" value={formatDueDate(typeof result.due_date === "string" ? result.due_date : null)} />
        {typeof result.created_at === "string" ? <Fact icon="time-outline" label="Created" value={formatTimestamp(result.created_at)} /> : null}
      </View>
      <Button label="View Tasks" icon="arrow-forward-outline" onPress={() => router.navigate("/tasks")} />
    </Card>;
  }
  if (call.name === "get_current_datetime" && typeof result.timezone === "string" && typeof result.date === "string" && typeof result.time === "string") {
    if (supportingClock) return null;
    return <Card style={styles.toolCard}>
      <View style={styles.toolHeader}><Glyph icon="time-outline" size={48} /><View style={styles.flex}>
        <Badge icon="checkmark-outline" tone="success">Clock checked</Badge>
        <Copy variant="title" heading>{formatClockTime(result.time)}</Copy>
      </View></View>
      <View style={styles.toolFacts}>
        <Fact icon="calendar-outline" label="Date" value={formatDueDate(result.date)} />
        <Fact icon="globe-outline" label="Timezone" value={result.timezone} />
      </View>
    </Card>;
  }
  if (call.name === "list_tasks" && typeof result.count === "number") {
    return <Card style={styles.toolCard}>
      <Copy variant="label">{result.count + (result.count === 1 ? " saved task" : " saved tasks")}</Copy>
      <Button label="View Tasks" onPress={() => router.navigate("/tasks")} secondary />
    </Card>;
  }
  if (call.name === "create_task" || call.name === "get_current_datetime") {
    return <Notice title="Tool result could not be confirmed" message="Review Agent details for the returned result." tone="amber" />;
  }
  return null;
}

function formatClockTime(value: string): string {
  const match = /^(\d{2}):(\d{2}):(\d{2})$/.exec(value);
  if (!match) return value;
  const hour = Number(match[1]);
  return (hour % 12 || 12) + ":" + match[2] + ":" + match[3] + (hour < 12 ? " AM" : " PM");
}

function Fact({ icon, label, value }: { icon: "calendar-outline" | "time-outline" | "globe-outline"; label: string; value: string }) {
  return <View style={styles.fact}>
    <Ionicons aria-hidden name={icon} size={17} color={colors.primaryInk} />
    <Copy muted variant="small">{label}</Copy>
    <Copy variant="label" style={styles.factValue}>{value}</Copy>
  </View>;
}

const styles = StyleSheet.create({
  flex: { flex: 1, minWidth: 0 },
  userRow: { flexDirection: "row", alignItems: "flex-start", gap: space.sm, justifyContent: "flex-end" },
  userBubble: { maxWidth: "84%", flexShrink: 1, backgroundColor: colors.primarySoft, borderRadius: radius.lg, borderBottomRightRadius: space.sm, paddingVertical: space.md, paddingHorizontal: space.lg },
  assistant: { gap: space.sm },
  response: { flexDirection: "row", alignItems: "flex-start", gap: space.sm },
  answerCard: { flex: 1, minWidth: 0, gap: space.sm },
  indented: { marginLeft: 22 },
  time: { alignSelf: "flex-end", paddingTop: space.xs },
  answerMeta: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  copy: { minHeight: 44, flexDirection: "row", alignItems: "center", gap: space.xs, paddingRight: space.md },
  sources: { gap: space.sm, paddingTop: space.md, borderTopColor: colors.border, borderTopWidth: 1 },
  sourceButton: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.background, borderLeftWidth: 3, borderColor: colors.border, borderLeftColor: colors.success, borderWidth: 1, flexDirection: "row", alignItems: "center", padding: space.sm, gap: space.sm },
  sheetFile: { flexDirection: "row", alignItems: "center", gap: space.md },
  excerpt: { backgroundColor: colors.surface },
  highlight: { backgroundColor: colors.lime, color: colors.primaryInk },
  toolCard: { gap: space.md, backgroundColor: "#F8F7E9" },
  calendar: { borderRadius: radius.md, backgroundColor: colors.lime, padding: space.xs },
  taskTitle: { fontSize: 19, lineHeight: 24, paddingTop: space.xs },
  toolHeader: { flexDirection: "row", alignItems: "center", gap: space.md },
  toolFacts: { gap: space.sm, borderTopWidth: 1, borderBottomWidth: 1, borderColor: colors.border, paddingVertical: space.sm },
  fact: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: space.sm },
  factValue: { flexShrink: 1, marginLeft: "auto", textAlign: "right" },
  detailsCard: { paddingVertical: 0, paddingHorizontal: space.md },
  detailsToggle: { minHeight: 48, flexDirection: "row", alignItems: "center", gap: space.sm },
  detailsBody: { gap: space.sm, paddingBottom: space.md },
  timeline: { flexDirection: "row", alignItems: "flex-start", gap: space.sm, borderLeftWidth: 1, borderLeftColor: colors.primarySoft, paddingLeft: space.sm },
  raw: { flex: 1, minWidth: 0, backgroundColor: colors.background, borderRadius: radius.sm, padding: space.sm, gap: space.xs },
});
