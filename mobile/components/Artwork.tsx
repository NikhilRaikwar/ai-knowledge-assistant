import { StyleSheet, View } from "react-native";
import Svg, { Circle, Defs, Ellipse, G, LinearGradient, Path, Rect, Stop, Text as SvgText } from "react-native-svg";

import { colors } from "@/src/theme";

export function FolioMark({ size = 46 }: { size?: number }) {
  return <Svg aria-hidden width={size} height={size} viewBox="0 0 64 64">
    <Defs><LinearGradient id="mark" x2="1" y2="1"><Stop stopColor="#234B2E" /><Stop offset="1" stopColor="#0E2B1C" /></LinearGradient></Defs>
    <Rect width="64" height="64" rx="17" fill="url(#mark)" />
    <Rect x="1" y="1" width="62" height="62" rx="16" fill="none" stroke="#74865B" strokeOpacity=".34" />
    <Path d="M14 25 32 15l18 10-18 10z" fill="#EDF1C0" />
    <Path d="m15 32 17 10 17-10M15 40l17 10 17-10" stroke="#E1EAB0" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" fill="none" />
  </Svg>;
}

export function Landscape() {
  return <View pointerEvents="none" style={StyleSheet.absoluteFill} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Svg width="100%" height="100%" viewBox="0 0 440 276" preserveAspectRatio="xMaxYMax slice">
      <Defs><LinearGradient id="mist" x1="0" y1="0" x2="0" y2="1"><Stop stopColor="#F6F2E9" stopOpacity="0"/><Stop offset=".92" stopColor="#F6F2E9" /></LinearGradient></Defs>
      <Circle cx="356" cy="101" r="29" fill="#F3DFB8" opacity=".82" />
      <Path d="M0 173 45 164 78 145 110 152 149 132 190 151 222 167 268 135 308 141 351 126 390 121 440 99V276H0Z" fill="#DCE0CA" />
      <Path d="m0 190 29-10 37 3 34-13 31 8 38-17 35 15 49-26 30 8 35-25 25 9 41-26 56-11v170H0Z" fill="#AEBB96" />
      <Path d="m0 233 59-23 39 3 58-15 39 3 41-26 37 8 37-35 16 4 37-28 33-11 44-10v173H0Z" fill="#6F865F" />
      <Path d="m231 269 49-26 58-32 29-37 32-19 41-24v145H231Z" fill="#405E41" />
      <Path d="M399 139q10-27 7-56m0 16 14-14m-13 20-18-12m17 19 21-7" stroke="#294834" strokeWidth="3" fill="none" />
      <Path d="M374 91q-4-8 9-10-2-8 17-9 6-9 24-7 17 4 12 10 15 0 14 9-8 6-31 5-6 5-22 1-11 5-23 1ZM401 103q12-11 30-8 13 2 8 9-14 6-38-1Z" fill="#2C5039" />
      <Rect y="134" width="440" height="142" fill="url(#mist)" />
    </Svg>
  </View>;
}

export function Leaves({ light = false }: { light?: boolean }) {
  return <Svg aria-hidden width="100%" height="100%" viewBox="0 0 160 130" preserveAspectRatio="xMaxYMid slice">
    <G fill={light ? "#C9D593" : "#8CA572"}>
      <Path d="M158 7Q114 6 97 49q38-4 61-42Z" opacity=".56" />
      <Path d="M134 39q-49-9-71 27 42 6 71-27Z" opacity=".34" />
      <Path d="M151 48q-40 15-42 57 36-13 42-57Z" opacity=".58" />
      <Path d="M113 64Q82 69 75 112q35-14 38-48Z" opacity=".46" />
      <Path d="M161 65q-28 18-22 62 24-20 22-62Z" opacity=".55" />
    </G>
    <Path d="M154 11q-30 41-68 85m44-58L83 61m46-11-11 38" fill="none" stroke={light ? "#DEE3AE" : "#829568"} strokeOpacity=".38" />
  </Svg>;
}

export function FileArt({ size = 120, kind = "upload" }: { size?: number; kind?: "upload" | "success" | "tasks" }) {
  return <Svg aria-hidden width={size} height={size * .76} viewBox="0 0 156 118">
    <Ellipse cx="76" cy="98" rx="53" ry="11" fill="#C9C2AE" opacity=".21" />
    {kind === "tasks" ? <G>
      <Rect x="40" y="31" width="76" height="64" rx="15" fill="#E3EFB8" stroke="#C3CF9D" strokeWidth="2"/>
      <Path d="M40 53h76M60 26v16m35-16v16m-36 28h13m12 0h12M59 81h13" fill="none" stroke="#315A34" strokeWidth="4" strokeLinecap="round"/>
    </G> : <G>
      <G transform="rotate(-13 63 60)">
        <Path d="M30 17h45l17 17v58q0 6-6 6H30q-6 0-6-6V23q0-6 6-6z" fill="#FFFDF5" stroke="#DBD4C4" strokeWidth="3" />
        <Path d="M75 17v14q0 3 3 3h14" fill="#EDE7D7" />
        <Path d="M38 35h29m-29 9h37m-37 9h32m-32 8h18" stroke="#C3C7B3" strokeWidth="3" strokeLinecap="round"/>
        <Rect x="30" y="59" width="44" height="22" rx="5" fill="#CB5140" />
        <SvgText x="52" y="74" textAnchor="middle" fill="#FFFDF6" fontSize="12" fontWeight="bold">PDF</SvgText>
      </G>
      {kind === "upload" ? <G transform="rotate(13 103 71)">
        <Rect x="77" y="37" width="55" height="66" rx="8" fill="#F7F5E9" stroke="#D5D1BE" strokeWidth="3"/>
        <Path d="M87 50h21m-21 9h33m-33 8h27" stroke="#B5BCA4" strokeWidth="3" strokeLinecap="round"/>
        <Rect x="83" y="70" width="38" height="20" rx="5" fill="#72905F"/>
        <SvgText x="102" y="84" textAnchor="middle" fill="#FFFDF6" fontSize="11" fontWeight="bold">TXT</SvgText>
      </G> : <G><Circle cx="112" cy="78" r="25" fill="#4F803D" stroke="#F8F3E6" strokeWidth="3"/><Path d="m102 78 7 7 13-15" stroke="#FFF9E7" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" fill="none"/></G>}
    </G>}
    <Path d="M16 41q1-8 8-9-7-2-8-9-2 7-9 9 7 1 9 9Zm123-12q1-7 8-9-7-1-8-8-1 7-8 8 7 2 8 9Z" fill="#C4C86D" />
  </Svg>;
}

export function DocumentTypeIcon({ filename, size = 40 }: { filename: string; size?: number }) {
  const pdf = /\.pdf$/i.test(filename);
  return <Svg aria-hidden width={size} height={size + 5} viewBox="0 0 40 45">
    <Path d="M8 2h17l11 11v24q0 6-6 6H10q-6 0-6-6V8q0-6 4-6z" fill={pdf ? colors.pdf : "#DADDD0"} />
    <Path d="M25 2v8q0 3 4 3h7Z" fill={pdf ? "#EFAD9E" : "#F3F4EA"} />
    <SvgText x="20" y="33" textAnchor="middle" fill={pdf ? "#FFFFFF" : colors.primaryInk} fontSize="10" fontWeight="bold">{pdf ? "PDF" : "TXT"}</SvgText>
  </Svg>;
}
