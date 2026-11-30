import { Platform } from "react-native";

export const colors = {
  background: "#F6F2E9", surface: "#FFFCF7", secondarySurface: "#F0ECE3",
  primary: "#173B29", primaryInk: "#102C20", primarySoft: "#E8EDDC",
  green: "#456B37", lime: "#E3EFB8", ink: "#15221A", body: "#292D28",
  muted: "#62665C", secondary: "#73766C", border: "#E3DED4",
  success: "#568C42", successInk: "#315A27", successSoft: "#EDF3DC",
  danger: "#A13E32", dangerSoft: "#F8DFD8", pdf: "#D65C4C",
  amber: "#805518", amberSoft: "#FAECD1",
};

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, section: 40 };
export const radius = { sm: 12, md: 16, lg: 22, xl: 30, pill: 999 };
export const contentWidth = 704;
export const fonts = { serif: "Fraunces_700Bold", sans: "DMSans_400Regular", medium: "DMSans_500Medium", bold: "DMSans_700Bold", reading: "Lora_400Regular", readingBold: "Lora_700Bold" };
export const type = {
  title: { fontSize: 34, lineHeight: 40, fontFamily: fonts.serif, letterSpacing: -1 },
  heading: { fontSize: 23, lineHeight: 29, fontFamily: fonts.serif, letterSpacing: -0.35 },
  label: { fontSize: 16, lineHeight: 22, fontFamily: fonts.bold },
  body: { fontSize: 16, lineHeight: 23, fontFamily: fonts.sans },
  reading: { fontSize: 17, lineHeight: 27, fontFamily: fonts.reading },
  small: { fontSize: 13, lineHeight: 19, fontFamily: fonts.sans },
  caption: { fontSize: 12, lineHeight: 17, fontFamily: fonts.medium },
} as const;
export const shadow = Platform.select({
  ios: { shadowColor: "#342718", shadowOpacity: 0.09, shadowRadius: 11, shadowOffset: { width: 0, height: 4 } },
  android: { elevation: 2, shadowColor: "#342718" },
  web: { boxShadow: "0 4px 15px rgba(52,39,24,0.075), 0 1px 2px rgba(52,39,24,0.05)" },
  default: {},
});
export const routeMeta = {
  rag: { label: "From your documents", icon: "document-text-outline", tone: "primary" },
  tool: { label: "Tool", icon: "flash-outline", tone: "success" },
  direct: { label: "Direct", icon: "chatbubble-outline", tone: "neutral" },
} as const;
