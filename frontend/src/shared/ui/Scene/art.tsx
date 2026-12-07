// The mirror scene's artwork (UX-DR7), converted from the 2026-11-11 mockup
// (mockups/index.html lines 503-515) by a one-off script. Every colour is a `--sc-*`
// token with no fallback (DESIGN.md «Scene tokens»). The room layers (FR-34, Story 8.1)
// are the mockup's named groups `-lag-moped`, `-lag-hjelm`, `-lag-lapp` and `-lag-sprekk`
// in both scenes, each `display: var(--lag-x, none)` (Scene.module.css), which the scene
// root sets from the view's room layers; the mockup's own colours are mapped to tokens.
// The mockup's glad scene has no crack, so a smaller one is scaled to its phone. The clip
// path's id comes from the caller, because ids must be unique when two scenes are on a page.
import styles from "./Scene.module.css";

type ArtProps = { glass: string };

/** Surface 07: the selfie in the mirror. */
export function SelfieArt({ glass }: ArtProps) {
  return (
    <>
      <clipPath id={glass}>
        <polygon points="63,159 281,159 291,763 53,763" />
      </clipPath>
      <rect width="390" height="844" fill="var(--sc-wall)" />
      <polygon points="0,150 150,108 150,520 0,600" fill="var(--sc-beam)" />
      <rect x="0" y="742" width="390" height="10" fill="var(--sc-trim)" />
      <rect x="0" y="752" width="390" height="92" fill="var(--sc-floor)" />
      <path d="M-40 752 L-70 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M24 752 L-6 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M88 752 L58 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M152 752 L122 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M216 752 L186 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M280 752 L250 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M344 752 L314 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M408 752 L378 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <polygon points="0,790 120,770 160,844 0,844" fill="var(--sc-floor-lit)" opacity=".6" />
      <polygon points="38,778 316,778 304,768 46,768" fill="var(--sc-frame-shadow)" opacity=".5" />
      <polygon points="54,150 290,150 300,772 44,772" fill="var(--sc-frame)" />
      <g data-group="sc-selfie-speilbilde" clipPath={`url(#${glass})`}>
        <rect x="0" y="0" width="390" height="844" fill="var(--sc-wall-mirror)" />
        <rect x="96" y="196" width="56" height="96" fill="var(--sc-sky)" />
        <g data-group="sc-selfie-lag-moped" className={styles.lagMoped}>
          <g transform="translate(99 262)">
            <circle cx="9" cy="25" r="6.5" fill="var(--sc-ink)" />
            <circle cx="9" cy="25" r="2.6" fill="var(--sc-sill)" />
            <circle cx="42" cy="25" r="6.5" fill="var(--sc-ink)" />
            <circle cx="42" cy="25" r="2.6" fill="var(--sc-sill)" />
            <path
              d="M4 19 C4 11 13 9 20 12 L22 20 H31 L35 8 L40 8 L44 22 L38 22 L36 26 H17 C15 20 10 18 4 19 Z"
              fill="var(--sc-moped)"
            />
            <path d="M5 11 C9 8 18 8 21 11 L20 13 H6 Z" fill="var(--sc-ink)" />
            <path
              d="M35 9 L33 3 L38 2"
              fill="none"
              stroke="var(--sc-ink)"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </g>
        </g>
        <path d="M124 196 V292 M96 244 H152" stroke="var(--sc-trim)" strokeWidth="5" />
        <rect
          x="92"
          y="192"
          width="64"
          height="104"
          fill="none"
          stroke="var(--sc-trim)"
          strokeWidth="6"
        />
        <polygon points="96,330 156,322 176,560 116,575" fill="var(--sc-door)" />
        <rect x="232" y="352" width="44" height="60" fill="var(--sc-poster)" />
        <circle cx="254" cy="374" r="12" fill="var(--sc-accent)" />
        <rect x="240" y="394" width="28" height="4" fill="var(--sc-ink)" />
        <rect x="0" y="612" width="390" height="240" fill="var(--sc-floor-mirror)" />
        <rect x="0" y="606" width="390" height="8" fill="var(--sc-sill)" />
        <polygon points="116,575 176,560 196,700 126,720" fill="var(--sc-floor-mirror-lit)" />
        <path d="M232 560 H300 V640 H232 Z" fill="var(--sc-bed)" />
        <path d="M232 560 C250 552 280 552 300 560 V574 H232 Z" fill="var(--sc-bed-shade)" />
        <rect x="226" y="640" width="80" height="12" fill="var(--sc-bed-base)" />
        <rect x="62" y="560" width="64" height="52" fill="var(--sc-box)" />
        <rect x="116" y="560" width="10" height="52" fill="var(--sc-box-shade)" />
        <rect x="89.0" y="560" width="10" height="12" fill="var(--sc-box-label)" />
        <path d="M62 572 H126" stroke="var(--sc-box-line)" strokeWidth="1.5" />
        <rect x="68" y="514" width="52" height="46" fill="var(--sc-box)" />
        <rect x="110" y="514" width="10" height="46" fill="var(--sc-box-shade)" />
        <rect x="89.0" y="514" width="10" height="12" fill="var(--sc-box-label)" />
        <path d="M68 526 H120" stroke="var(--sc-box-line)" strokeWidth="1.5" />
        <g data-group="sc-selfie-lag-hjelm" className={styles.lagMoped}>
          <path
            d="M72 514 C68 488 84 474 100 478 C114 481 120 496 117 514 Z"
            fill="var(--sc-moped)"
          />
          <path
            d="M98 490 C108 488 116 492 118 500 L117 506 L99 506 C95 500 95 494 98 490 Z"
            fill="var(--sc-ink)"
          />
          <path
            d="M74 504 C80 506 88 507 96 506"
            fill="none"
            stroke="var(--sc-glint)"
            strokeWidth="2"
            opacity=".5"
          />
        </g>
        <g data-group="sc-selfie-figur" transform="translate(206 332.0) scale(0.4100)">
          <ellipse cx="6" cy="1000" rx="150" ry="16" fill="var(--sc-shadow)" opacity=".5" />
          <g transform="scale(1.0 1)">
            <path
              d="M-86 470 L-4 470 L-12 968 L-92 968 C-98 800 -100 640 -86 470 Z"
              fill="var(--sc-pants)"
            />
            <path d="M4 470 L88 470 C100 640 100 800 94 968 L14 968 Z" fill="var(--sc-pants)" />
            <path
              d="M40 470 L88 470 C100 640 100 800 94 968 L56 968 C62 800 58 620 40 470 Z"
              fill="var(--sc-pants-shade)"
            />
            <path d="M-4 480 L-10 700" stroke="var(--sc-pants-shade)" strokeWidth="4" />
            <path
              d="M-60 900 C-40 910 -26 908 -14 900"
              stroke="var(--sc-pants-shade)"
              strokeWidth="4"
              fill="none"
            />
            <path
              d="M-98 954 C-104 972 -102 990 -90 996 L-2 996 C6 990 6 970 -4 954 Z"
              fill="var(--sc-shoe)"
            />
            <rect x="-102" y="986" width="108" height="12" rx="5" fill="var(--sc-sole)" />
            <path
              d="M10 954 C4 972 6 990 18 996 L104 996 C112 990 112 970 102 954 Z"
              fill="var(--sc-shoe)"
            />
            <rect x="6" y="986" width="106" height="12" rx="5" fill="var(--sc-sole)" />
            <path
              d="M-90 168 C-66 148 -28 144 0 148 C28 144 66 148 90 168 C106 210 110 320 104 440 C104 466 100 482 92 494 L-92 494 C-100 482 -104 466 -104 440 C-110 320 -106 210 -90 168 Z"
              fill="var(--sc-hoodie)"
            />
            <path
              d="M30 150 C60 150 80 156 90 168 C106 210 110 320 104 440 C104 466 100 482 92 494 L44 494 C64 420 62 260 30 150 Z"
              fill="var(--sc-hoodie-shade)"
            />
            <rect x="-94" y="470" width="190" height="26" rx="6" fill="var(--sc-hoodie-shade)" />
            <path
              d="M-52 372 L52 372 L60 452 L-60 452 Z"
              fill="var(--sc-hoodie-shade)"
              opacity=".55"
            />
            <path
              d="M-44 150 C-40 196 40 196 44 150 C30 134 -30 134 -44 150 Z"
              fill="var(--sc-hoodie-shade)"
            />
          </g>
          <g transform="translate(0 140) scale(1.2) translate(0 -140)" />
          <g transform="translate(0 140) scale(1.2) translate(0 -140)">
            <rect x="-17" y="118" width="34" height="44" fill="var(--sc-skin-shade)" />
            <ellipse cx="2" cy="76" rx="46" ry="60" fill="var(--sc-skin)" />
            <path
              d="M24 24 C48 40 52 90 40 118 C30 130 18 136 4 136 C30 110 36 60 24 24 Z"
              fill="var(--sc-skin-shade)"
            />
            <ellipse cx="47" cy="84" rx="8" ry="13" fill="var(--sc-skin-shade)" />
            <path
              d="M-48 70 C-56 18 -26 -12 6 -10 C42 -8 60 22 52 72 C48 52 42 40 32 34 C16 44 -12 32 -28 42 C-38 48 -44 58 -48 70 Z"
              fill="var(--sc-hair)"
            />
            <path d="M-30 4 C-14 -6 12 -8 28 0 C12 2 -6 6 -22 16 Z" fill="var(--sc-hair-hi)" />
            <ellipse cx="26" cy="72" rx="4" ry="5" fill="var(--sc-ink)" />
            <path
              d="M18 58 C24 54 32 55 38 59"
              stroke="var(--sc-hair)"
              strokeWidth="4"
              fill="none"
              strokeLinecap="round"
            />
          </g>
          <path
            d="M-90 170 C-112 210 -124 270 -122 320 C-120 344 -108 356 -88 352 C-60 300 -36 200 -24 126 L-60 112 C-70 160 -86 220 -96 270 C-96 240 -92 200 -78 180 Z"
            fill="var(--sc-hoodie)"
            stroke="var(--sc-hoodie-line)"
            strokeWidth="3.5"
            strokeLinejoin="round"
          />
          <path
            d="M-122 320 C-120 344 -108 356 -88 352 C-84 344 -80 336 -78 328 C-96 330 -112 326 -122 320 Z"
            fill="var(--sc-hoodie-shade)"
          />
          <g transform="translate(0 140) scale(1.2) translate(0 -140)">
            <g transform="rotate(-6 -30 76)">
              <rect x="-62" y="18" width="60" height="112" rx="12" fill="var(--sc-phone)" />
              <g data-group="sc-selfie-lag-sprekk" className={styles.lagSprekk}>
                <path
                  d="M-6 30 L-22 58 L-14 72 L-34 96 L-28 128 M-22 58 L-44 66 L-58 60 M-14 72 L-3 80 M-34 96 L-52 100"
                  fill="none"
                  stroke="var(--sc-glint)"
                  strokeWidth="4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </g>
              <rect x="-56" y="24" width="28" height="31" rx="8" fill="var(--sc-phone-shade)" />
              <circle cx="-48" cy="32" r="5" fill="var(--sc-ink)" />
              <circle cx="-36" cy="32" r="5" fill="var(--sc-ink)" />
              <circle cx="-48" cy="46" r="5" fill="var(--sc-ink)" />
              <circle cx="-36" cy="46" r="2.4" fill="var(--sc-flash)" />
              <rect x="-70" y="78" width="30" height="13" rx="6.5" fill="var(--sc-skin)" />
              <path d="M-48 80 v9" stroke="var(--sc-skin-shade)" strokeWidth="2" />
              <rect x="-70" y="93" width="30" height="13" rx="6.5" fill="var(--sc-skin)" />
              <path d="M-48 95 v9" stroke="var(--sc-skin-shade)" strokeWidth="2" />
              <rect x="-70" y="108" width="30" height="13" rx="6.5" fill="var(--sc-skin)" />
              <path d="M-48 110 v9" stroke="var(--sc-skin-shade)" strokeWidth="2" />
              <path
                d="M-66 120 C-70 134 -64 148 -50 150 C-36 150 -28 140 -30 128 Z"
                fill="var(--sc-skin)"
              />
            </g>
          </g>
          <path
            d="M86 168 C110 200 122 260 120 320 C118 360 98 400 64 430 L44 410 C70 380 86 352 88 320 C90 280 84 230 76 200 Z"
            fill="var(--sc-hoodie-shade)"
          />
          <path d="M64 430 L44 410 C38 418 36 428 42 436 Z" fill="var(--sc-hoodie-line)" />
        </g>
        <polygon points="63,159 134,159 63,563 53,603" fill="var(--sc-glint)" opacity=".10" />
        <polygon points="164,159 184,159 93,643 83,653" fill="var(--sc-glint)" opacity=".08" />
      </g>
      <polygon
        points="63,159 281,159 291,763 53,763"
        fill="none"
        stroke="var(--sc-glint)"
        strokeWidth="1.5"
        opacity=".5"
      />
      <g
        data-group="sc-selfie-lag-lapp"
        className={styles.lagLapp}
        transform="translate(2 68) rotate(7 284 232)"
      >
        <rect
          x="262"
          y="219"
          width="42"
          height="28"
          rx="3"
          fill="var(--sc-licence)"
          stroke="var(--sc-ink)"
          strokeWidth="1.2"
        />
        <rect x="266" y="226" width="10" height="13" rx="1.5" fill="var(--sc-bed-base)" />
        <path
          d="M280 228 H299 M280 233 H295 M280 238 H298"
          stroke="var(--sc-hair-hi)"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </g>
      <circle cx="167" cy="352" r="14" fill="var(--sc-glint)" opacity=".4" />
      <circle cx="167" cy="352" r="5" fill="var(--sc-glint)" />
      <path
        d="M167 352 L181.0 352.0"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L182.6 367.6"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L167.0 366.0"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L151.5 367.6"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L153.0 352.0"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L151.4 336.5"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L167.0 338.0"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
      <path
        d="M167 352 L182.5 336.4"
        stroke="var(--sc-glint)"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity=".85"
      />
    </>
  );
}

/** Surface 13: the glad reflection. */
export function GladArt({ glass }: ArtProps) {
  return (
    <>
      <clipPath id={glass}>
        <polygon points="63,159 281,159 291,763 53,763" />
      </clipPath>
      <rect width="390" height="844" fill="var(--sc-wall)" />
      <polygon points="0,150 150,108 150,520 0,600" fill="var(--sc-beam)" />
      <rect x="0" y="742" width="390" height="10" fill="var(--sc-trim)" />
      <rect x="0" y="752" width="390" height="92" fill="var(--sc-floor)" />
      <path d="M-40 752 L-70 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M24 752 L-6 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M88 752 L58 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M152 752 L122 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M216 752 L186 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M280 752 L250 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M344 752 L314 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <path d="M408 752 L378 844" stroke="var(--sc-floor-line)" strokeWidth="1.5" />
      <polygon points="0,790 120,770 160,844 0,844" fill="var(--sc-floor-lit)" opacity=".6" />
      <polygon points="38,778 316,778 304,768 46,768" fill="var(--sc-frame-shadow)" opacity=".5" />
      <polygon points="54,150 290,150 300,772 44,772" fill="var(--sc-frame)" />
      <g data-group="sc-glad-speilbilde" clipPath={`url(#${glass})`}>
        <rect x="0" y="0" width="390" height="844" fill="var(--sc-wall-mirror)" />
        <rect x="96" y="196" width="56" height="96" fill="var(--sc-sky)" />
        <g data-group="sc-glad-lag-moped" className={styles.lagMoped}>
          <g transform="translate(99 262)">
            <circle cx="9" cy="25" r="6.5" fill="var(--sc-ink)" />
            <circle cx="9" cy="25" r="2.6" fill="var(--sc-sill)" />
            <circle cx="42" cy="25" r="6.5" fill="var(--sc-ink)" />
            <circle cx="42" cy="25" r="2.6" fill="var(--sc-sill)" />
            <path
              d="M4 19 C4 11 13 9 20 12 L22 20 H31 L35 8 L40 8 L44 22 L38 22 L36 26 H17 C15 20 10 18 4 19 Z"
              fill="var(--sc-moped)"
            />
            <path d="M5 11 C9 8 18 8 21 11 L20 13 H6 Z" fill="var(--sc-ink)" />
            <path
              d="M35 9 L33 3 L38 2"
              fill="none"
              stroke="var(--sc-ink)"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </g>
        </g>
        <path d="M124 196 V292 M96 244 H152" stroke="var(--sc-trim)" strokeWidth="5" />
        <rect
          x="92"
          y="192"
          width="64"
          height="104"
          fill="none"
          stroke="var(--sc-trim)"
          strokeWidth="6"
        />
        <polygon points="96,330 156,322 176,560 116,575" fill="var(--sc-door)" />
        <rect x="232" y="352" width="44" height="60" fill="var(--sc-poster)" />
        <circle cx="254" cy="374" r="12" fill="var(--sc-accent)" />
        <rect x="240" y="394" width="28" height="4" fill="var(--sc-ink)" />
        <rect x="0" y="612" width="390" height="240" fill="var(--sc-floor-mirror)" />
        <rect x="0" y="606" width="390" height="8" fill="var(--sc-sill)" />
        <polygon points="116,575 176,560 196,700 126,720" fill="var(--sc-floor-mirror-lit)" />
        <path d="M232 560 H300 V640 H232 Z" fill="var(--sc-bed)" />
        <path d="M232 560 C250 552 280 552 300 560 V574 H232 Z" fill="var(--sc-bed-shade)" />
        <rect x="226" y="640" width="80" height="12" fill="var(--sc-bed-base)" />
        <rect x="62" y="560" width="64" height="52" fill="var(--sc-box)" />
        <rect x="116" y="560" width="10" height="52" fill="var(--sc-box-shade)" />
        <rect x="89.0" y="560" width="10" height="12" fill="var(--sc-box-label)" />
        <path d="M62 572 H126" stroke="var(--sc-box-line)" strokeWidth="1.5" />
        <rect x="68" y="514" width="52" height="46" fill="var(--sc-box)" />
        <rect x="110" y="514" width="10" height="46" fill="var(--sc-box-shade)" />
        <rect x="89.0" y="514" width="10" height="12" fill="var(--sc-box-label)" />
        <path d="M68 526 H120" stroke="var(--sc-box-line)" strokeWidth="1.5" />
        <g data-group="sc-glad-lag-hjelm" className={styles.lagMoped}>
          <path
            d="M72 514 C68 488 84 474 100 478 C114 481 120 496 117 514 Z"
            fill="var(--sc-moped)"
          />
          <path
            d="M98 490 C108 488 116 492 118 500 L117 506 L99 506 C95 500 95 494 98 490 Z"
            fill="var(--sc-ink)"
          />
          <path
            d="M74 504 C80 506 88 507 96 506"
            fill="none"
            stroke="var(--sc-glint)"
            strokeWidth="2"
            opacity=".5"
          />
        </g>
        <g data-group="sc-glad-figur" transform="translate(206 332.0) scale(0.4100)">
          <ellipse cx="6" cy="1000" rx="150" ry="16" fill="var(--sc-shadow)" opacity=".5" />
          <g transform="scale(1.0 1)">
            <path
              d="M-86 470 L-4 470 L-12 968 L-92 968 C-98 800 -100 640 -86 470 Z"
              fill="var(--sc-pants)"
            />
            <path d="M4 470 L88 470 C100 640 100 800 94 968 L14 968 Z" fill="var(--sc-pants)" />
            <path
              d="M40 470 L88 470 C100 640 100 800 94 968 L56 968 C62 800 58 620 40 470 Z"
              fill="var(--sc-pants-shade)"
            />
            <path d="M-4 480 L-10 700" stroke="var(--sc-pants-shade)" strokeWidth="4" />
            <path
              d="M-60 900 C-40 910 -26 908 -14 900"
              stroke="var(--sc-pants-shade)"
              strokeWidth="4"
              fill="none"
            />
            <path
              d="M-98 954 C-104 972 -102 990 -90 996 L-2 996 C6 990 6 970 -4 954 Z"
              fill="var(--sc-shoe)"
            />
            <rect x="-102" y="986" width="108" height="12" rx="5" fill="var(--sc-sole)" />
            <path
              d="M10 954 C4 972 6 990 18 996 L104 996 C112 990 112 970 102 954 Z"
              fill="var(--sc-shoe)"
            />
            <rect x="6" y="986" width="106" height="12" rx="5" fill="var(--sc-sole)" />
            <path
              d="M-90 168 C-66 148 -28 144 0 148 C28 144 66 148 90 168 C106 210 110 320 104 440 C104 466 100 482 92 494 L-92 494 C-100 482 -104 466 -104 440 C-110 320 -106 210 -90 168 Z"
              fill="var(--sc-hoodie)"
            />
            <path
              d="M30 150 C60 150 80 156 90 168 C106 210 110 320 104 440 C104 466 100 482 92 494 L44 494 C64 420 62 260 30 150 Z"
              fill="var(--sc-hoodie-shade)"
            />
            <rect x="-94" y="470" width="190" height="26" rx="6" fill="var(--sc-hoodie-shade)" />
            <path
              d="M-52 372 L52 372 L60 452 L-60 452 Z"
              fill="var(--sc-hoodie-shade)"
              opacity=".55"
            />
            <path
              d="M-44 150 C-40 196 40 196 44 150 C30 134 -30 134 -44 150 Z"
              fill="var(--sc-hoodie-shade)"
            />
          </g>
          <g transform="translate(0 140) scale(1.2) translate(0 -140)" />
          <g transform="translate(0 140) scale(1.2) translate(0 -140)">
            <rect x="-17" y="118" width="34" height="44" fill="var(--sc-skin-shade)" />
            <ellipse cx="2" cy="76" rx="46" ry="60" fill="var(--sc-skin)" />
            <path
              d="M24 24 C48 40 52 90 40 118 C30 130 18 136 4 136 C30 110 36 60 24 24 Z"
              fill="var(--sc-skin-shade)"
            />
            <ellipse cx="47" cy="84" rx="8" ry="13" fill="var(--sc-skin-shade)" />
            <path
              d="M-48 70 C-56 18 -26 -12 6 -10 C42 -8 60 22 52 72 C48 52 42 40 32 34 C16 44 -12 32 -28 42 C-38 48 -44 58 -48 70 Z"
              fill="var(--sc-hair)"
            />
            <path d="M-30 4 C-14 -6 12 -8 28 0 C12 2 -6 6 -22 16 Z" fill="var(--sc-hair-hi)" />
            <ellipse cx="-18" cy="72.0" rx="4.5" ry="5.5" fill="var(--sc-ink)" />
            <path
              d="M-28 58 C-22 54 -14 54 -8 58"
              stroke="var(--sc-hair)"
              strokeWidth="4"
              fill="none"
              strokeLinecap="round"
            />
            <ellipse cx="22" cy="72.0" rx="4.5" ry="5.5" fill="var(--sc-ink)" />
            <path
              d="M12 58 C18 54 26 54 32 58"
              stroke="var(--sc-hair)"
              strokeWidth="4"
              fill="none"
              strokeLinecap="round"
            />
            <path
              d="M4 76 C2 86 0 92 6 94"
              stroke="var(--sc-skin-shade)"
              strokeWidth="3"
              fill="none"
              strokeLinecap="round"
            />
            <path d="M-12 104 C-4 126 18 126 26 104 Z" fill="var(--sc-ink)" />
            <path
              d="M-8 106 C0 112 14 112 22 106 L20 110 C12 114 2 114 -6 110 Z"
              fill="var(--sc-glint)"
            />
            <ellipse cx="-26" cy="96" rx="9" ry="5" fill="var(--sc-accent)" opacity=".18" />
            <ellipse cx="32" cy="96" rx="9" ry="5" fill="var(--sc-accent)" opacity=".18" />
          </g>
          <path
            d="M-90.0 168 C-112.0 210 -118.0 300 -114.0 400 C-112.0 430 -108.0 450 -104.0 466 L-82.0 462 C-84.0 430 -86.0 400 -86.0 360 C-86.0 300 -84.0 240 -78.0 200 Z"
            fill="var(--sc-hoodie)"
            stroke="var(--sc-hoodie-line)"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <ellipse cx="-94.0" cy="478" rx="15" ry="19" fill="var(--sc-skin)" />
          <path
            d="M90.0 168 C112.0 210 118.0 300 114.0 400 C112.0 430 108.0 450 104.0 466 L82.0 462 C84.0 430 86.0 400 86.0 360 C86.0 300 84.0 240 78.0 200 Z"
            fill="var(--sc-hoodie-shade)"
            stroke="var(--sc-hoodie-line)"
            strokeWidth="3"
            strokeLinejoin="round"
          />
          <ellipse cx="94.0" cy="478" rx="15" ry="19" fill="var(--sc-skin)" />
          <rect
            x="94.0"
            y="452"
            width="22"
            height="40"
            rx="5"
            fill="var(--sc-phone)"
            transform="rotate(8 104.0 470)"
          />
          <g
            data-group="sc-glad-lag-sprekk"
            className={styles.lagSprekk}
            transform="rotate(8 104.0 470)"
          >
            <path
              d="M114.5 456.3 L108.7 466.3 L111.6 471.3 L104.3 479.9 L106.5 491.3 M108.7 466.3 L100.6 469.1 L95.5 467.0 M111.6 471.3 L115.6 474.1 M104.3 479.9 L97.7 481.3"
              fill="none"
              stroke="var(--sc-glint)"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </g>
        </g>
        <polygon points="63,159 134,159 63,563 53,603" fill="var(--sc-glint)" opacity=".10" />
        <polygon points="164,159 184,159 93,643 83,653" fill="var(--sc-glint)" opacity=".08" />
      </g>
      <polygon
        points="63,159 281,159 291,763 53,763"
        fill="none"
        stroke="var(--sc-glint)"
        strokeWidth="1.5"
        opacity=".5"
      />
      <g
        data-group="sc-glad-lag-lapp"
        className={styles.lagLapp}
        transform="translate(2 68) rotate(7 284 232)"
      >
        <rect
          x="262"
          y="219"
          width="42"
          height="28"
          rx="3"
          fill="var(--sc-licence)"
          stroke="var(--sc-ink)"
          strokeWidth="1.2"
        />
        <rect x="266" y="226" width="10" height="13" rx="1.5" fill="var(--sc-bed-base)" />
        <path
          d="M280 228 H299 M280 233 H295 M280 238 H298"
          stroke="var(--sc-hair-hi)"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </g>
    </>
  );
}
