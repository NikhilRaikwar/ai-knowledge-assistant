import { router, Stack } from "expo-router";
import { StyleSheet } from "react-native";

import { EmptyState, Rail, Screen } from "@/components/ui";

export default function NotFoundScreen() {
  return <Screen>
    <Stack.Screen options={{ title: "Page not found", headerShown: false }} />
    <Rail style={styles.content}>
      <EmptyState icon="compass-outline" title="Page not found" message="This link doesn’t open a screen in Folio." action={{ label: "Back to Library", run: () => router.replace("/library") }} />
    </Rail>
  </Screen>;
}

const styles = StyleSheet.create({ content: { flex: 1, justifyContent: "center" } });
