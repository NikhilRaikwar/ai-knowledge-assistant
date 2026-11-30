import { Redirect, useLocalSearchParams } from "expo-router";

export default function LegacyChatRoute() {
  const { compose } = useLocalSearchParams<{ compose?: string }>();
  return <Redirect href={{ pathname: "/", params: compose ? { compose } : {} }} />;
}
