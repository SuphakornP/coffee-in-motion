# Coffee in Motion

A scroll-driven pour-over study built with Blender, TypeScript, and Vite. Follow the same dose of coffee through **Beans**, **Grind**, **Prepare**, **Drip**, and **Sip**. Scroll backward to reverse the grinder, separate the filter assembly, or rewind the pour.

Each camera has 120 rendered frames. The site loads nearby frames as you scroll and uses a separate portrait composition on phones. [Watch the 11-second preview](studio/Coffee%20in%20Motion%20preview.mp4).

## Run locally

Use Node.js 22.12 or later. From this directory:

```sh
npm ci
npm run dev
```

For the production site:

```sh
npm run build
npm run preview
```

Open the address Vite prints. The production files in `dist/` can also be served from the root of a static host.

## Using the experience

Scroll, tap a chapter along the bottom, or open **Chapter index**. The button beside the brewing cue advances one chapter. **Brew again** returns to the first bean. Chapter links accept keyboard focus. The bottom rail also supports Left, Right, Home, and End.

With reduced motion enabled in the operating system, the experience becomes five illustrated chapters. The site selects its portrait composition on portrait screens up to 760 CSS pixels wide.

## Editing the sequence

Open the [editable scene](studio/Coffee%20in%20Motion.blend) in Blender. Frames 0, 22, 44, 68, and 101 mark the chapter boundaries. The scene contains separate desktop and portrait cameras, a sculpted coffee bean, articulated equipment, and animated liquid levels.

The source scripts beside the scene rebuild the geometry, materials and timeline. To re-render edits made directly to the saved Blender file, run the following from the project directory with Blender on your path:

```sh
blender --background --python studio/sequence.py -- --render --cpu
```

To regenerate the scene from Python, add `--build` after the argument separator. On a Metal-capable Mac, omit `--cpu` to use the GPU. Pass `--frames 0,33,53,88,117` to render just the five chapter posters and their matching frames. Rebuild the website after changing the assets.
