import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

/* The share card is the hero's self-linting moment, frozen: the headline
   with its misspelling squiggled and the diagnostic card open. Dark theme
   tokens from globals.css, hardcoded because satori can't read CSS vars. */

export const alt = "Cvlinter: find and fix problems in your CV";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// Read once at build time: the card has no per-request data, so it's
// prerendered.
const font = (name: string) =>
  readFile(join(process.cwd(), "src/assets", name));

const INK = "#f0ede8";
const INK_SOFT = "#a8a29a";
const INK_FAINT = "#6f6a63";
const ACCENT = "#c9821e";
const ERROR = "#c25450";

function Squiggle({ width }: { width: number }) {
  let d = "M0 4 Q 3 0 6 4";
  for (let x = 12; x <= width; x += 6) d += ` T ${x} 4`;
  return (
    <svg width={width} height={8} viewBox={`0 0 ${width} 8`}>
      <path d={d} stroke={ERROR} strokeWidth={2.5} fill="none" />
    </svg>
  );
}

export default async function OpenGraphImage() {
  const [regular, medium] = await Promise.all([
    font("GeistMono-Regular.ttf"),
    font("GeistMono-Medium.ttf"),
  ]);

  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: 72,
        backgroundColor: "#1a1917",
        fontFamily: "GeistMono",
      }}
    >
      <div style={{ display: "flex", fontSize: 34, color: ACCENT }}>
        cvlinter_
      </div>

      <div style={{ display: "flex", flexDirection: "column" }}>
        <div
          style={{
            display: "flex",
            fontSize: 56,
            fontWeight: 500,
            color: INK,
            whiteSpace: "pre",
          }}
        >
          Find and fix{" "}
          <span
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
            }}
          >
            problms
            <Squiggle width={235} />
          </span>{" "}
          in your CV.
        </div>
        <div
          style={{
            display: "flex",
            fontSize: 30,
            color: INK_SOFT,
            marginTop: 16,
          }}
        >
          Then see what you could earn next.
        </div>

        <div
          style={{
            display: "flex",
            flexDirection: "column",
            marginTop: 44,
            padding: "20px 28px",
            borderRadius: 10,
            border: "1px solid #35322f",
            backgroundColor: "#232120",
            alignSelf: "flex-start",
          }}
        >
          <div style={{ display: "flex", fontSize: 26, color: INK_SOFT }}>
            Did you mean &quot;problems&quot;?
            <span style={{ color: INK_FAINT, marginLeft: 18 }}>
              cvlinter(typo)
            </span>
          </div>
          <div
            style={{
              display: "flex",
              fontSize: 26,
              color: ACCENT,
              marginTop: 14,
            }}
          >
            Quick fix →
          </div>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          fontSize: 24,
          color: INK_FAINT,
        }}
      >
        <div style={{ display: "flex" }}>
          Free and open source. We don&apos;t store your CV.
        </div>
        <div style={{ display: "flex", color: INK_SOFT }}>cvlinter.com</div>
      </div>
    </div>,
    {
      ...size,
      fonts: [
        { name: "GeistMono", data: regular, weight: 400 },
        { name: "GeistMono", data: medium, weight: 500 },
      ],
    },
  );
}
