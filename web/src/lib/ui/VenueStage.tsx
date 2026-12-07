import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";

import { ESTADO_LABEL, ESTADO_VAR, type MesaEnMapa } from "./VenueMapStill";

// three.js stage of the venue (R3 override): isometric orthographic camera, primitives only (tables as volumes with
// stools, low cut-away walls, bar counter, door gap). Soft sway only. DPR <= 2, 30 fps, paused when the tab is hidden
// or the stage is off screen. Colors come only from the CSS tokens and follow the theme toggle.
// Table labels are real HTML buttons placed over the canvas, so keyboard and screen readers work as on the still map.

const W = 100;
const D = 78;
const TW = 14;
const TD = 10;
const FPS = 30;

type Three = typeof import("three");

function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888888";
}

// plan coords of a table, same mapping as the still map
const planXY = (m: MesaEnMapa) => ({ x: m.plano_x * 0.82 + 4, y: m.plano_y * 0.82 + 14 });

export function VenueStage({
  mesas,
  seleccion,
  onSelect,
  className,
  onFail,
}: {
  mesas: MesaEnMapa[];
  seleccion?: number | null;
  onSelect?: (lugarId: number) => void;
  className?: string;
  onFail: () => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [labels, setLabels] = useState<Record<number, { left: number; top: number }>>({});
  const live = useRef({ mesas, seleccion, onSelect });
  useLayoutEffect(() => {
    live.current = { mesas, seleccion, onSelect };
  });
  const repaint = useRef<() => void>(() => {});

  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    import("three")
      .then((T) => {
        if (disposed || !host.current) return;
        try {
          cleanup = mount(T, host.current, live, setLabels, repaint);
        } catch {
          onFail();
        }
      })
      .catch(() => onFail());
    return () => {
      disposed = true;
      cleanup();
    };
    // mount once; data changes go through `live` + repaint
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => repaint.current(), [mesas, seleccion]);

  const key = (id: number) => (e: KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSelect?.(id);
    }
  };

  return (
    <div ref={host} role="group" aria-label="Mapa del local" data-stage="three" className={className} style={{ position: "relative", width: "100%", aspectRatio: "16 / 10", maxHeight: "calc(100svh - 330px)", minHeight: 260 }}>
      {mesas.map((m) => {
        const pos = labels[m.lugar_id];
        if (!pos) return null;
        const sel = seleccion === m.lugar_id;
        return (
          <button
            key={m.lugar_id}
            type="button"
            aria-pressed={sel}
            aria-label={`${m.nombre}: ${ESTADO_LABEL[m.estado]}${m.detalle ? `, ${m.detalle}` : ""}`}
            onClick={() => onSelect?.(m.lugar_id)}
            onKeyDown={key(m.lugar_id)}
            className={`absolute -translate-x-1/2 -translate-y-full rounded-lg border bg-[var(--surface)] text-[var(--text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--text)] ${sel ? "border-[var(--text)]" : "border-[var(--line)]"} ${m.estado === "cuenta" ? "aya-blink" : ""}`}
            style={{ left: `${pos.left}%`, top: `${pos.top}%`, marginTop: -3 }}
          >
            <span className="hidden px-2.5 py-1 text-xs leading-tight md:block">
              <span className="flex items-center gap-1.5 font-semibold">
                <span aria-hidden className="inline-block size-2 rounded-full" style={{ background: `var(${ESTADO_VAR[m.estado]})` }} />
                {m.nombre}
              </span>
              {m.detalle && <span className="tnum block text-[var(--text-2)]">{m.detalle}</span>}
            </span>
            <span className="tnum grid size-8 place-items-center text-sm font-bold md:hidden">{m.lugar_id}</span>
          </button>
        );
      })}
    </div>
  );
}

type Live = { current: { mesas: MesaEnMapa[]; seleccion?: number | null; onSelect?: (id: number) => void } };

function mount(
  T: Three,
  el: HTMLDivElement,
  live: Live,
  setLabels: (l: Record<number, { left: number; top: number }>) => void,
  repaint: { current: () => void },
): () => void {
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.domElement.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block";
  renderer.domElement.setAttribute("aria-hidden", "true");
  el.prepend(renderer.domElement);

  const scene = new T.Scene();
  const world = new T.Group();
  world.position.set(-W / 2, 0, -D / 2); // center the floor on the origin
  scene.add(world);

  scene.add(new T.HemisphereLight(0xffffff, 0x888888, 1.6));
  const sun = new T.DirectionalLight(0xffffff, 1.4);
  sun.position.set(40, 90, 30);
  scene.add(sun);

  // isometric orthographic camera
  const cam = new T.OrthographicCamera(-1, 1, 1, -1, -500, 500);
  cam.position.set(100, 100 * Math.tan(Math.PI / 6) * Math.SQRT2, 100);
  cam.lookAt(0, 0, 0);

  const geos: import("three").BufferGeometry[] = [];
  const mats: import("three").Material[] = [];
  const mat = (cssVar: string) => {
    const m = new T.MeshLambertMaterial({ color: token(cssVar) });
    m.userData.cssVar = cssVar;
    mats.push(m);
    return m;
  };
  const box = (x: number, z: number, w: number, d: number, h: number, m: import("three").Material, parent = world) => {
    const g = new T.BoxGeometry(w, h, d);
    geos.push(g);
    const mesh = new T.Mesh(g, m);
    mesh.position.set(x + w / 2, h / 2, z + d / 2);
    parent.add(mesh);
    return mesh;
  };
  const stool = (x: number, z: number, m: import("three").Material, parent: import("three").Object3D) => {
    const g = new T.CylinderGeometry(1.5, 1.2, 2.4, 16);
    geos.push(g);
    const s = new T.Mesh(g, m);
    s.position.set(x, 1.2, z);
    parent.add(s);
  };

  const floorM = mat("--floor");
  const wallM = mat("--wall");
  box(0, 0, W, D, 0.4, floorM).position.y = -0.2;
  box(0, -2, W, 2, 6, wallM); // back wall
  box(-2, 0, 2, 30, 6, wallM); // left wall, door gap 30..44
  box(-2, 44, 2, D - 44, 6, wallM);
  box(60, 2, 36, 6, 7, wallM); // bar counter

  const stateM: Record<string, import("three").MeshLambertMaterial> = {};
  for (const [estado, v] of Object.entries(ESTADO_VAR)) stateM[estado] = mat(v) as import("three").MeshLambertMaterial;
  const selM = new T.LineBasicMaterial({ color: token("--text"), depthTest: false });
  selM.userData.cssVar = "--text";
  mats.push(selM);

  type Table = { id: number; group: import("three").Group; top: import("three").Mesh; ring: import("three").LineLoop; phase: number };
  let tables: Table[] = [];
  const tablesRoot = new T.Group();
  world.add(tablesRoot);

  function buildTables() {
    tablesRoot.clear();
    tables = live.current.mesas.map((m, i) => {
      const { x, y } = planXY(m);
      const g = new T.Group();
      const top = box(x, y, TW, TD, 5, stateM[m.estado], g);
      top.userData.lugarId = m.lugar_id;
      for (const [sx, sz] of [
        [x + 3, y - 3],
        [x + TW - 3, y - 3],
        [x - 3, y + TD / 2],
        [x + 3, y + TD + 3],
        [x + TW - 3, y + TD + 3],
      ])
        stool(sx, sz, wallM, g);
      // selection outline: rectangle on the floor traced from the table footprint (+1.5 margin)
      const pad = 1.5;
      const eg = new T.BufferGeometry().setFromPoints([
        new T.Vector3(x - pad, 0.6, y - pad),
        new T.Vector3(x + TW + pad, 0.6, y - pad),
        new T.Vector3(x + TW + pad, 0.6, y + TD + pad),
        new T.Vector3(x - pad, 0.6, y + TD + pad),
      ]);
      geos.push(eg);
      const ring = new T.LineLoop(eg, selM);
      ring.renderOrder = 10;
      g.add(ring);
      tablesRoot.add(g);
      return { id: m.lugar_id, group: g, top, ring, phase: i * 0.9 };
    });
  }

  function paintTables() {
    const byId = new Map(live.current.mesas.map((m) => [m.lugar_id, m]));
    if (tables.length !== byId.size || tables.some((t) => !byId.has(t.id))) buildTables();
    for (const t of tables) {
      const m = byId.get(t.id)!;
      t.top.material = stateM[m.estado];
      t.ring.visible = live.current.seleccion === t.id;
    }
  }

  function recolor() {
    for (const m of mats) (m as import("three").MeshLambertMaterial).color?.set(token(m.userData.cssVar as string));
  }

  // fit the camera frustum to the host box and place the HTML labels
  const v = new T.Vector3();
  function layout() {
    const w = el.clientWidth || 1;
    const h = el.clientHeight || 1;
    renderer.setSize(w, h, false);
    const half = 40;
    const aspect = w / h;
    cam.left = -half * Math.max(aspect, 1.1);
    cam.right = half * Math.max(aspect, 1.1);
    cam.top = cam.right / aspect;
    cam.bottom = -cam.top;
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld();
    world.updateMatrixWorld(true);
    const out: Record<number, { left: number; top: number }> = {};
    for (const m of live.current.mesas) {
      const { x, y } = planXY(m);
      v.set(x + TW / 2, 5, y + TD / 2).applyMatrix4(world.matrixWorld).project(cam);
      const left = ((v.x + 1) / 2) * 100;
      v.set(x, 5, y).applyMatrix4(world.matrixWorld).project(cam); // back vertex: label sits above the tabletop
      out[m.lugar_id] = { left, top: ((1 - v.y) / 2) * 100 };
    }
    setLabels(out);
  }

  // click on a table volume
  const ray = new T.Raycaster();
  const ndc = new T.Vector2();
  const onClick = (e: MouseEvent) => {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, cam);
    const hit = ray.intersectObjects(tables.map((t) => t.top))[0];
    const id = hit?.object.userData.lugarId as number | undefined;
    if (id != null) live.current.onSelect?.(id);
  };
  renderer.domElement.addEventListener("click", onClick);

  // render loop: 30 fps, soft sway, paused when hidden or off screen
  let raf = 0;
  let last = 0;
  let visible = true;
  const t0 = performance.now();
  const frame = (now: number) => {
    raf = requestAnimationFrame(frame);
    if (!visible || document.hidden || now - last < 1000 / FPS) return;
    last = now;
    const t = (now - t0) / 1000;
    world.rotation.y = Math.sin(t * 0.25) * 0.025; // soft sway only
    for (const tb of tables) tb.group.position.y = tb.ring.visible ? 0.6 + Math.sin(t * 2 + tb.phase) * 0.25 : 0;
    renderer.render(scene, cam);
  };

  buildTables();
  paintTables();
  layout();
  renderer.render(scene, cam);
  raf = requestAnimationFrame(frame);

  repaint.current = () => {
    paintTables();
    layout();
    renderer.render(scene, cam);
  };

  const ro = new ResizeObserver(() => repaint.current());
  ro.observe(el);
  const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
  io.observe(el);
  const themeObs = new MutationObserver(() => {
    recolor();
    renderer.render(scene, cam);
  });
  themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  const mq = matchMedia("(prefers-color-scheme: dark)");
  const onScheme = () => {
    recolor();
    renderer.render(scene, cam);
  };
  mq.addEventListener("change", onScheme);

  return () => {
    cancelAnimationFrame(raf);
    ro.disconnect();
    io.disconnect();
    themeObs.disconnect();
    mq.removeEventListener("change", onScheme);
    renderer.domElement.removeEventListener("click", onClick);
    repaint.current = () => {};
    geos.forEach((g) => g.dispose());
    mats.forEach((m) => m.dispose());
    renderer.dispose();
    renderer.domElement.remove();
  };
}
