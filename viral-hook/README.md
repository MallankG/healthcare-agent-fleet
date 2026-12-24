# Relay hook film

The fast-cut hook films in `demo/relay-hook-60s.mp4` and `demo/relay-hook-7s.mp4`, made with the [viral-hook-launch](https://github.com/atharvamhaske/viral-hook-launch) skill (MIT). A Remotion project; needs Node 22.18+.

```bash
npm install
npm run render   # out/hook.mp4
npm run sheet    # out/sheet.png, one frame per scene (7 s cut)
```

- Words, colour and pictures: `src/brand.json`, written from Relay's own site copy. `public/brand/` holds the logo, font and screenshots read from relay-care-demo.vercel.app (`npm run brand -- <url>` re-reads them and overwrites the words).
- Length: `STRETCH` in `src/timeline.ts`. `8.53` gives 60 s, `1` gives the native 7 s.
- Music: `public/brand/bed.mp3`, Sascha Ende, ende.app (CC BY 4.0). Credit it when posting.
- The first seconds flash between light and dark; say so when posting.
