import { router } from "expo-router";
import { RefreshControl, ScrollView, StyleSheet, View } from "react-native";

import { FileArt } from "@/components/Artwork";
import { Entrance } from "@/components/Motion";
import { AppBar, Badge, Button, Card, Copy, EmptyState, Glyph, Notice, Rail, Screen, Skeletons } from "@/components/ui";
import { listTasks } from "@/src/api";
import { formatDueDate, formatTimestamp } from "@/src/format";
import { colors, radius, space } from "@/src/theme";
import type { TaskInfo } from "@/src/types";
import { useResource } from "@/src/useResource";

const openComposer = () => router.navigate({ pathname: "/", params: { compose: "task" } });

export default function TasksScreen() {
  const resource = useResource(listTasks);
  const tasks = resource.data ?? [];
  const groups = new Map<string, TaskInfo[]>();
  for (const task of tasks) {
    const bucket = task.due_date ?? "";
    if (!groups.has(bucket)) groups.set(bucket, []);
    groups.get(bucket)?.push(task);
  }
  const byDate = [...groups].sort(([a], [b]) => !a ? 1 : !b ? -1 : a.localeCompare(b));
  const refresh = () => { void resource.load(true); };
  return <Screen>
    <AppBar />
    <ScrollView showsVerticalScrollIndicator={false} refreshControl={<RefreshControl refreshing={resource.refreshing} onRefresh={refresh} tintColor={colors.primary} />}>
      <Rail style={styles.content}>
        <View style={styles.row}>
          <View style={styles.flex}><Copy variant="title" heading>Tasks</Copy><Copy muted>Keep track of what the Assistant saved.</Copy></View>
          {resource.data !== null ? <Badge tone="primary" icon="calendar-outline">{tasks.length + (tasks.length === 1 ? " task" : " tasks")}</Badge> : null}
        </View>
        <Entrance delay={48}><Card elevated style={styles.create}>
          <View style={styles.row}>
            <FileArt kind="tasks" size={85} />
            <View style={styles.flex}><Copy variant="heading" heading>Capture a to-do</Copy><Copy variant="small" muted>Describe the task and include a due date if you have one.</Copy></View>
          </View>
          <Button label="Create with AI" icon="arrow-forward-outline" onPress={openComposer} />
        </Card></Entrance>

        <View style={styles.row}>
          <Copy variant="heading" heading style={styles.flex}>Saved tasks</Copy>
          <Button label="Refresh tasks" icon="refresh-outline" iconOnly secondary onPress={refresh} />
        </View>
        {resource.loading ? <Skeletons label="Loading tasks" /> : null}
        {resource.error ? <Notice title="Couldn’t load tasks" message={resource.error} action={{ label: "Try again", run: refresh }} /> : null}
        {!resource.loading && !resource.error && tasks.length === 0 ? <EmptyState icon="calendar-clear-outline" illustration={<FileArt kind="tasks" />} title="No tasks yet" message="Tasks you create in Assistant will appear here." /> : null}
        {byDate.map(([date, items]) => <View key={date} style={styles.group}>
          <Copy muted variant="caption">{date ? formatDueDate(date) : "No due date"}</Copy>
          {items.map((task, index) => <Entrance key={task.id} delay={Math.min(index, 4) * 45}><TaskRow task={task} /></Entrance>)}
        </View>)}
      </Rail>
    </ScrollView>
  </Screen>;
}

function TaskRow({ task }: { task: TaskInfo }) {
  return <Card style={styles.task}>
    <Glyph icon="calendar-outline" />
    <View style={styles.taskBody}>
      <Copy variant="label">{task.title}</Copy>
      {task.description ? <Copy variant="small" muted>{task.description}</Copy> : null}
      <View style={styles.meta}><Badge tone={task.due_date ? "primary" : "neutral"} icon="time-outline">{task.due_date ? "Due " + formatDueDate(task.due_date) : "No due date"}</Badge></View>
      <Copy variant="small" muted>{"Created " + formatTimestamp(task.created_at)}</Copy>
    </View>
  </Card>;
}

const styles = StyleSheet.create({
  content: { paddingTop: space.xl, paddingBottom: space.xxl, gap: space.md },
  flex: { flex: 1, minWidth: 0 },
  row: { flexDirection: "row", alignItems: "center", gap: space.sm, marginBottom: space.xs },
  create: { backgroundColor: colors.primarySoft, borderColor: colors.border, borderRadius: radius.xl, gap: space.md, marginBottom: space.sm },
  group: { gap: space.sm },
  task: { flexDirection: "row", gap: space.md, alignItems: "flex-start" },
  taskBody: { flex: 1, minWidth: 0, gap: space.xs },
  meta: { flexDirection: "row", flexWrap: "wrap", marginVertical: space.xs },
});
