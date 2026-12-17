import StudyReport from "./StudyReport";
import React, { useState as state, useEffect as effect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Moon,
  Sun,
  Mail,
  LockKeyhole,
  Eye,
  EyeOff,
  ArrowRight,
  CircleHelp,
  ShieldCheck,
  X,
  UserRound,
  ScanLine,
  LogOut,
  Upload,
  Plus,
  Minus,
  RotateCcw,
  Download,
  MousePointer2,
  Trash2,
  ArrowLeft,
  ChevronRight,
  LoaderCircle,
  Activity,
  Layers,
  Scan,
  FileText,
  Check,
} from "lucide-react";
import { motion } from "framer-motion";
import Chart from "chart.js/auto";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./style.css";
async function api(path, data, method) {
  const multipart = data instanceof FormData;
  let r = await fetch("/api/" + path, {
    method: method || (data ? "POST" : "GET"),
    headers: multipart ? {} : { "Content-Type": "application/json" },
    body: multipart ? data : JSON.stringify(data),
  });
  if (r.status === 401 && path !== "login" && path !== "me") location.reload();
  if (!r.headers.get("content-type")?.includes("application/json")) {
    if (r.status === 413)
      throw Error("Upload exceeds the hosting provider’s limit.");
    throw Error("The API is unavailable. Wait a minute and try again.");
  }
  let json = await r.json();
  if (!r.ok)
    throw Error(
      typeof json.detail === "string"
        ? json.detail
        : "Check the information and try again.",
    );
  return json;
}
function App() {
  let [dark, D] = state(localStorage.dark === "true"),
    [user, U] = state(null),
    [modal, M] = state(""),
    [loading, L] = state(true);
  effect(() => {
    api("me")
      .then(U)
      .catch(() => {})
      .finally(() => L(false));
  }, []);
  return (
    <div className={dark ? "app dark" : "app"}>
      <header>
        <div className="brand">
          <svg width="42" height="42" viewBox="0 0 44 44" fill="none">
            <rect width="44" height="44" rx="13" fill="#2463f6" />
            <g stroke="white" strokeWidth="2.2" strokeLinecap="round">
              <path d="M22 12C15 7 7 12 11 22C13 27 13 35 17 34C20 33 19 24 22 24S24 34 27 34S31 26 33 21C36 12 30 8 25 11L20 14" />
            </g>
            <circle cx="22" cy="19" r="2" fill="#8ffaff" />
          </svg>
          Neuro<span>Dent</span>
        </div>
        <nav>
          <button
            aria-label="Toggle theme"
            onClick={() => {
              localStorage.dark = !dark;
              D(!dark);
            }}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <i />
          <button onClick={() => M("Help center")}>
            <CircleHelp />
            Help center
          </button>
          {user && (
            <button
              onClick={async () => {
                await api("logout", {});
                U(null);
              }}
            >
              <LogOut />
              Sign out
            </button>
          )}
        </nav>
      </header>
      {loading ? (
        <LoaderCircle className="animate-spin m-auto" />
      ) : user ? (
        <Workspace user={user} />
      ) : (
        <Auth {...{ U, M }} />
      )}
      <footer>
        <span>© 2026 NeuroDent</span>
        <span>
          <ShieldCheck />
          For research use only
        </span>
        <div>
          <button onClick={() => M("Privacy")}>Privacy</button>
          <button onClick={() => M("Terms of use")}>Terms of use</button>
        </div>
      </footer>
      {modal && (
        <div className="veil" onClick={() => M("")}>
          <section role="dialog" onClick={(e) => e.stopPropagation()}>
            <button
              className="float-right"
              aria-label="Close"
              onClick={() => M("")}
            >
              <X />
            </button>
            <h2>{modal}</h2>
            <p>
              {
                {
                  "Help center":
                    "Create an account with your email and a unique password, then upload a de-identified panoramic X-ray. Review the image or outline a canal manually. Run AI analysis to estimate the bony canal and lower wisdom teeth. The report shows the shortest projected gaps. Review the regions and the traced margins against the original before measuring. For account recovery, contact your local project administrator with your registered email.",
                  Privacy:
                    "Study images, measurements, annotations and reports are stored on this server under your account until you delete the study. Upload only de-identified scans you are authorized to use. Authentication uses an HTTP-only session cookie.",
                  "Terms of use":
                    "For authorized research with de-identified images only. Results are experimental and require expert verification. Never use this system to make treatment decisions or plan surgery.",
                  "Reset password":
                    "Ask your project administrator to verify your identity and reset your password using the account management command in the installation guide.",
                }[modal]
              }
            </p>
          </section>
        </div>
      )}
    </div>
  );
}
const slides = [
  [
    "Dental nerve mapping",
    "Trace the inferior alveolar canal on panoramic X-rays.",
  ],
  [
    "Anatomical landmarks",
    "Locate and review key mandibular reference points.",
  ],
  [
    "Morphological analysis",
    "Measure canal geometry and export research reports.",
  ],
];
function Auth({ U, M }) {
  let [create, C] = state(false),
    [show, S] = state(false),
    [error, E] = state(""),
    [busy, B] = state(false),
    [slide, T] = state(0);
  async function submit(e) {
    e.preventDefault();
    B(true);
    E("");
    try {
      U(
        await api(
          create ? "register" : "login",
          Object.fromEntries(new FormData(e.target)),
        ),
      );
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <main className="login">
      <motion.article
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="art">
          <div className="tag">
            <ScanLine /> OPG ANALYSIS
          </div>
          <div className="caption">
            <motion.div
              key={slide}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
            >
              <h2>{slides[slide][0]}</h2>
              <p>{slides[slide][1]}</p>
            </motion.div>
            <div className="dots">
              {slides.map(([name], i) => (
                <button
                  aria-label={name}
                  key={name}
                  className={i === slide ? "on" : ""}
                  onClick={() => T(i)}
                />
              ))}
            </div>
          </div>
        </div>
        <form onSubmit={submit} key={String(create)}>
          <h1>{create ? "Create account" : "Welcome back"}</h1>
          <p>
            {create
              ? "Set up your NeuroDent research workspace."
              : "Sign in to your NeuroDent workspace."}
          </p>
          {create && (
            <label>
              Full name
              <div className="input">
                <UserRound />
                <input
                  name="name"
                  required
                  maxLength="80"
                  placeholder="Enter your full name"
                />
              </div>
            </label>
          )}
          <label>
            Email address
            <div className="input">
              <Mail />
              <input
                type="email"
                autoComplete="email"
                name="email"
                placeholder="Enter your email"
                required
              />
            </div>
          </label>
          <label>
            Password
            <div className="input">
              <LockKeyhole />
              <input
                type={show ? "text" : "password"}
                name="password"
                autoComplete={create ? "new-password" : "current-password"}
                minLength={create ? 10 : 1}
                placeholder={
                  create ? "At least 10 characters" : "Enter your password"
                }
                required
              />
              <button
                type="button"
                aria-label="Show or hide password"
                onClick={() => S(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {!create && (
            <div className="remember">
              <label>
                <input type="checkbox" name="remember" />
                Remember me
              </label>
              <button type="button" onClick={() => M("Reset password")}>
                Forgot password?
              </button>
            </div>
          )}
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {busy ? (
              <LoaderCircle className="animate-spin" />
            ) : create ? (
              "Create account"
            ) : (
              "Sign in"
            )}
            <ArrowRight />
          </button>
          <div className="switch">
            {create ? "Already have an account?" : "Don’t have an account?"}{" "}
            <button
              type="button"
              onClick={() => {
                C(!create);
                S(false);
                E("");
              }}
            >
              {create ? "Sign in" : "Create account"}
            </button>
          </div>
        </form>
      </motion.article>
    </main>
  );
}
function Workspace({ user }) {
  let [studies, A] = state([]),
    [item, I] = state(),
    [err, E] = state(""),
    [busy, B] = state(false);
  function run(fn) {
    E("");
    B(true);
    fn()
      .catch((e) => E(e.message))
      .finally(() => B(false));
  }
  effect(() => {
    if (err)
      document
        .querySelector('.desk [role="alert"]')
        ?.scrollIntoView({ block: "center" });
  }, [err]);
  const reload = () => api("studies").then(A);
  effect(() => run(reload), []);
  async function upload(e) {
    e.preventDefault();
    let data = new FormData(e.target);
    run(async () => {
      I(await api("studies", data));
      await reload();
    });
  }
  return (
    <main className="desk">
      {err && <p role="alert">{err}</p>}
      {item ? (
        <Viewer
          key={item.id}
          {...{ item, I, run, busy, user }}
          back={() =>
            run(async () => {
              await reload();
              I(null);
            })
          }
        />
      ) : (
        <>
          <h1>Study workspace</h1>
          <p>
            {user.name} ·{" "}
            {user.version
              ? "Model " + user.version
              : "Manual review available · Model weights not installed"}
          </p>
          <div className="grid md:grid-cols-[2fr_3fr] gap-6 mt-7">
            <section>
              <h2>New study</h2>
              <form onSubmit={upload}>
                <label>
                  Patient code
                  <input
                    className="input"
                    required
                    name="code"
                    pattern="[A-Za-z0-9_\x2D]{1,40}"
                    placeholder="De-identified ID"
                  />
                </label>
                <label className="drop">
                  <Upload /> Select panoramic X-ray
                  <input
                    type="file"
                    name="file"
                    required
                    accept=".png,.jpeg,.jpg,.dcm,.dicom,.tiff,.tif"
                  />
                </label>
                <p>
                  PNG, JPEG, TIFF or DICOM · Up to 25 MB. Remove identifiers
                  from the image before uploading.
                </p>
                <button disabled={busy} className="primary">
                  Open study <ArrowRight />
                </button>
              </form>
            </section>
            <section>
              <h2>Study history</h2>
              {studies.length ? (
                studies.map((s) => (
                  <button key={s.id} className="row" onClick={() => I(s)}>
                    <Scan />
                    {s.code}
                    <small>
                      {s.date} · {s.result?.source || "Uploaded"}
                    </small>
                    <ChevronRight />
                  </button>
                ))
              ) : (
                <p className="my-10">Your uploaded studies will appear here.</p>
              )}
            </section>
          </div>
        </>
      )}
    </main>
  );
}
function Plot({ values }) {
  let ref = useRef();
  effect(() => {
    let chart = new Chart(ref.current, {
      type: "line",
      data: {
        labels: values.map((_, i) => i + 1),
        datasets: [
          {
            label: "Width (px)",
            data: values,
            borderColor: "#347aff",
            pointRadius: 0,
          },
        ],
      },
      options: { animation: false },
    });
    return () => chart.destroy();
  }, [values]);
  return <canvas ref={ref} />;
}
function Viewer({ item: s, I, run, busy, user, back }) {
  let [z, Z] = state(1),
    [b, B] = state(100),
    [c, C] = state(100),
    [o, O] = state(100),
    [pan, P] = state([0, 0]),
    drag = useRef(),
    [layer, L] = state("overlay"),
    [mode, M] = state("Pan"),
    [pts, T] = state([]),
    [polygons, G] = state([]),
    [marks, K] = state([]),
    [revision, R] = state(0);
  let url = "/api/studies/" + s.id + "/",
    res = s.result,
    source = (k) => url + k + "?v=" + revision + "&retry=" + retry,
    edit = mode !== "Pan";
  const resultPanel = useRef(null);
  const reportPanel = useRef(null);
  function viewTracing() {
    resultPanel.current?.scrollIntoView({ block: "start" });
  }
  function startTooth() {
    M("Pan");
    L("original");
    setTooth([]);
    setPlacing(true);
    viewTracing();
  }
  function updateReport(settings) {
    run(async () => {
      I(await api("studies/" + s.id + "/wisdom", settings));
      R(revision + 1);
      L("overlay");
      fail("");
    });
  }
  const [failed, fail] = state("");
  const [retry, refresh] = state(0);
  const [refining, refine] = state(false);
  const vertex = useRef(null);
  const [tooth, setTooth] = state(null);
  const [placing, setPlacing] = state(false);
  const gaps = res?.wisdom || [];
  function finishTooth() {
    setTooth(null);
    resultPanel.current?.scrollIntoView({ block: "start" });
    setPlacing(false);
    L("overlay");
    resetView();
  }
  function saveTooth(remove) {
    const side =
      remove ||
      (tooth[0][0] < Math.floor(s.w / 2) ? "image left" : "image right");
    if (
      gaps.some((g) => g.side === side) &&
      !confirm(
        (remove ? "Remove" : "Replace") +
          " the saved tooth outline on " +
          side +
          "?",
      )
    )
      return;
    run(async () => {
      const updated = await api(
        "studies/" + s.id + "/wisdom",
        remove
          ? { remove }
          : {
              outline: tooth,
            },
      );
      I(updated);
      R(revision + 1);
      finishTooth();
      fail("");
    });
  }
  function resetView() {
    P([0, 0]);
    Z(1);
    B(100);
    C(100);
    O(100);
  }
  effect(() => {
    if (res)
      (reportPanel.current || resultPanel.current)?.scrollIntoView({
        block: "start",
      });
  }, [res]);
  function coordinates(e) {
    const r = e.currentTarget.getBoundingClientRect();
    const pixel = (v, n) => Math.max(0, Math.min(n - 1, Math.round(v * n)));
    return [
      pixel((e.clientX - r.left) / r.width, s.w),
      pixel((e.clientY - r.top) / r.height, s.h),
    ];
  }
  function point(e) {
    if (busy || !e.isPrimary) return;
    const p = coordinates(e);
    if (placing) {
      if (tooth.length < 256) setTooth([...tooth, p]);
      return;
    }
    if (e.target.dataset.handle) {
      // On small screens adjacent handles can overlap. Prefer the closest center.
      let best = Infinity;
      polygons.forEach((poly, i) =>
        poly.forEach(([x, y], j) => {
          const d = (x - p[0]) ** 2 + (y - p[1]) ** 2;
          if (d < best) {
            vertex.current = [i, j];
            best = d;
          }
        }),
      );
      e.currentTarget.setPointerCapture(e.pointerId);
    } else if (mode === "Canal") T([...pts, p]);
    else if (edit) K([...marks, { name: mode, xy: p }]);
    else {
      drag.current = [e.clientX - pan[0], e.clientY - pan[1]];
      e.currentTarget.setPointerCapture(e.pointerId);
    }
  }
  function stopDrag() {
    vertex.current = drag.current = null;
  }
  function toggleRefinement() {
    if (
      !refining &&
      (pts.length || polygons.length || marks.length) &&
      !confirm("Replace unsaved edits with the saved tracing?")
    )
      return;
    G(refining ? [] : res.outlines);
    K(refining ? [] : res.marks.map(({ name, xy }) => ({ name, xy })));
    T([]);
    M("Pan");
    L(refining ? "overlay" : "original");
    refine(!refining);
    resultPanel.current?.scrollIntoView({ block: "start" });
    resetView();
  }
  function analyze(auto) {
    if (
      auto &&
      (pts.length || polygons.length) &&
      !confirm("Discard unsaved polygons and estimate the canal automatically?")
    )
      return;
    if (res && !confirm("Replace the current analysis and exports?")) return;
    run(async () => {
      I(
        await api(
          "studies/" + s.id + "/analyze",
          auto
            ? { marks }
            : { polygons: pts.length ? [...polygons, pts] : polygons, marks },
        ),
      );
      G([]);
      K([]);
      T([]);
      M("Pan");
      R(revision + 1);
      L("overlay");
      refine(false);
      resetView();
      fail("");
    });
  }
  return (
    <>
      <div className="flex items-center gap-4 mb-4">
        <button disabled={busy} onClick={back}>
          <ArrowLeft />
          Studies
        </button>
        <h2>{s.code}</h2>
        <button
          className="ml-auto"
          aria-label="Delete study"
          disabled={busy}
          onClick={() =>
            confirm("Delete this study and all results permanently?") &&
            run(async () => {
              await api("studies/" + s.id, undefined, "DELETE");
              back();
            })
          }
        >
          <Trash2 />
        </button>
      </div>
      {res && !refining && !tooth && (
        <div ref={reportPanel}>
          <StudyReport
            key={revision}
            study={s}
            wisdomModel={user.wisdom_model}
            source={source}
            save={updateReport}
            busy={busy || !!(pts.length || marks.length || polygons.length)}
            edit={viewTracing}
            outline={startTooth}
            retry={() => refresh(retry + 1)}
          />
        </div>
      )}
      <div className="grid lg:grid-cols-[minmax(0,1fr)_330px] gap-5">
        <section ref={resultPanel} className="viewer min-w-0">
          {res && (
            <>
              <div className="flex items-center flex-wrap gap-2 justify-between">
                <h2>
                  {refining
                    ? "Edit canal outline"
                    : res.experimental
                      ? "Canal estimates"
                      : res.source + " measurements"}
                </h2>
                {!refining && (
                  <a download href={source("annotated")}>
                    <Download />
                    Annotated X-ray
                  </a>
                )}
              </div>
              {!refining && <p role="status">{res.summary}</p>}
            </>
          )}
          <div className="flex gap-3 flex-wrap items-center">
            <button
              aria-label="Zoom out"
              onClick={() => Z(Math.max(0.5, z - 0.25))}
            >
              <Minus />
            </button>
            {z * 100}%
            <button
              aria-label="Zoom in"
              onClick={() => Z(Math.min(6, z + 0.25))}
            >
              <Plus />
            </button>
            <button onClick={resetView}>
              <RotateCcw /> Reset
            </button>
          </div>
          <div className="stage">
            <div
              style={{
                transform:
                  "translate(" +
                  pan[0] +
                  "px," +
                  pan[1] +
                  "px) scale(" +
                  z +
                  ")",
                position: "relative",
                width: "100%",
              }}
            >
              <img
                src={url + "original?retry=" + retry}
                alt="Original panoramic X-ray"
                draggable={false}
                onError={() => fail("original")}
                width={s.w}
                height={s.h}
                style={{
                  width: "100%",
                  filter: "brightness(" + b + "%) contrast(" + c + "%)",
                }}
              />
              {res && !["original", "path", "regions"].includes(layer) && (
                <img
                  className="absolute inset-0 w-full"
                  src={source(layer)}
                  alt={layer}
                  draggable={false}
                  onError={() => fail(layer)}
                  style={{
                    opacity: ["mask", "skeleton"].includes(layer) ? 1 : o / 100,
                  }}
                />
              )}
              <svg
                className="absolute inset-0 w-full h-full touch-none"
                style={{ cursor: edit || placing ? "crosshair" : "grab" }}
                viewBox={"0 0 " + s.w + " " + s.h}
                preserveAspectRatio="none"
                onPointerDown={point}
                onPointerMove={(e) => {
                  if (!e.isPrimary || busy) return;
                  if (vertex.current) {
                    const [i, j] = vertex.current;
                    const p = coordinates(e);
                    G((previous) =>
                      previous.map((poly, k) =>
                        k !== i ? poly : poly.map((v, l) => (l === j ? p : v)),
                      ),
                    );
                  } else if (drag.current)
                    P([
                      e.clientX - drag.current[0],
                      e.clientY - drag.current[1],
                    ]);
                }}
                onLostPointerCapture={stopDrag}
                onPointerUp={stopDrag}
                onPointerCancel={stopDrag}
              >
                {res && (
                  <g pointerEvents="none" opacity={o / 100}>
                    {["overlay", "path"].includes(layer) &&
                      res.paths.map(({ polyline }, i) => (
                        <g
                          key={i}
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          fill="none"
                        >
                          <polyline
                            points={polyline.join(" ")}
                            stroke="#062837"
                            strokeWidth="4"
                            vectorEffect="non-scaling-stroke"
                          />
                          <polyline
                            points={polyline.join(" ")}
                            stroke="#ffde21"
                            strokeDasharray="6 3"
                            strokeWidth="2.2"
                            vectorEffect="non-scaling-stroke"
                          />
                        </g>
                      ))}
                    {layer === "regions" &&
                      res.regions.map(({ boundary }, i) => (
                        <polygon
                          key={i}
                          points={boundary.join(" ")}
                          stroke="#ffbf32"
                          fill="#ffbf3244"
                          strokeWidth="2"
                          vectorEffect="non-scaling-stroke"
                        />
                      ))}
                  </g>
                )}
                {tooth && (
                  <g pointerEvents="none">
                    <polygon
                      points={tooth.join(" ")}
                      fill="#febe261c"
                      stroke="#ffbe26"
                      strokeWidth="2"
                      vectorEffect="non-scaling-stroke"
                    />
                    {tooth.map(([x, y], i) => (
                      <circle
                        key={i}
                        cx={x}
                        cy={y}
                        r={s.w / (165 * z)}
                        fill="gold"
                        stroke="#111"
                        strokeWidth="1"
                        vectorEffect="non-scaling-stroke"
                      />
                    ))}
                  </g>
                )}
                {layer === "overlay" &&
                  !tooth &&
                  gaps.map((g) => (
                    <g key={g.side} opacity={o / 100} pointerEvents="none">
                      <polygon
                        points={g.outline.join(" ")}
                        fill="none"
                        stroke="#d5282a"
                        strokeWidth="1.6"
                        vectorEffect="non-scaling-stroke"
                      />
                      {g.segment && (
                        <polyline
                          points={g.segment.join(" ")}
                          stroke="#145ae2"
                          strokeWidth="3"
                          vectorEffect="non-scaling-stroke"
                          strokeLinecap="round"
                        />
                      )}
                      {g.segment?.map(([x, y], i) => (
                        <circle
                          key={i}
                          cx={x}
                          cy={y}
                          r={s.w / (150 * z)}
                          fill="#145ae2"
                          stroke="#32122c"
                          strokeWidth="1"
                          vectorEffect="non-scaling-stroke"
                        />
                      ))}
                    </g>
                  ))}
                {[...polygons, pts].map((a, i) => (
                  <polygon
                    key={i}
                    points={a.join(" ")}
                    fill="#00e5ff44"
                    stroke="cyan"
                    strokeWidth={s.w / 500}
                  />
                ))}
                {[...pts, ...marks.map((m) => m.xy)].map(([x, y], i) => (
                  <circle key={i} cx={x} cy={y} r={s.w / 250} fill="gold" />
                ))}
                {refining &&
                  polygons.map((poly, i) =>
                    poly.map(([x, y], j) => (
                      <circle
                        key={i + "," + j}
                        data-handle={i + "," + j}
                        cx={x}
                        cy={y}
                        r={s.w / (90 * z)}
                        fill="#ffcf44"
                        stroke="#07182e"
                        strokeWidth={s.w / (600 * z)}
                        style={{ cursor: "move" }}
                      />
                    )),
                  )}
              </svg>
            </div>
          </div>
          {(failed === "original" || failed === layer) && (
            <p role="alert">
              Could not load the {failed} image.{" "}
              <button
                onClick={() => {
                  refresh(retry + 1);
                  fail("");
                }}
              >
                Retry
              </button>
            </p>
          )}
          {res && (
            <div className="result-panel">
              {tooth && (
                <div>
                  <strong>Outline one lower wisdom tooth</strong>
                  <p>
                    Tap around the crown and all roots. The last point connects
                    to the first automatically. Switch to Pan to move the X-ray.
                  </p>
                  <div className="flex gap-2 flex-wrap my-2">
                    <button
                      disabled={busy}
                      onClick={() => setPlacing(!placing)}
                    >
                      {placing ? "Switch to pan" : "Resume drawing"}
                    </button>
                    <button
                      disabled={busy || !tooth.length}
                      onClick={() => setTooth(tooth.slice(0, -1))}
                    >
                      Undo point
                    </button>
                    <button disabled={busy} onClick={finishTooth}>
                      Cancel
                    </button>
                  </div>
                  <button
                    aria-pressed="true"
                    disabled={busy || tooth.length < 3}
                    onClick={() => saveTooth()}
                  >
                    {busy ? "Measuring…" : "Measure gap"} · {tooth.length}{" "}
                    points
                  </button>
                </div>
              )}
              {!refining && !tooth && !!gaps.length && (
                <div className="my-3" role="status">
                  <strong>Wisdom tooth to canal · 2D</strong>
                  {gaps.map((g) => (
                    <div key={g.side} className="gap-value">
                      {g.side} · {g.source || "Manual"} ·{" "}
                      <strong>
                        {g.distance_px == null
                          ? "No trace"
                          : g.distance_px.toFixed(2) +
                            " px" +
                            (g.distance_mm != null
                              ? " · " + g.distance_mm.toFixed(2) + " mm"
                              : "")}
                      </strong>
                      {g.status === "overlap" ? " · Projected overlap" : ""}
                      <button
                        disabled={busy}
                        aria-label={"Remove tooth on " + g.side}
                        onClick={() => saveTooth(g.side)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                  <small>
                    Red tooth outline · Blue gap or overlap point. Check the
                    roots and full canal trace. A 2D image cannot confirm nerve
                    contact or true clearance.
                  </small>
                </div>
              )}
              {!tooth && (
                <>
                  {!refining && (
                    <>
                      <small>
                        {
                          {
                            overlay: "Yellow centerline · Green canal mask",
                            path: "Yellow centerline",
                            regions:
                              "Amber regions show approximate canal locations.",
                            mask: "White pixels show the canal mask.",
                            skeleton: "White pixels show the skeleton.",
                            landmarks: "Numbered landmark positions",
                            original: "Original X-ray",
                          }[layer]
                        }
                      </small>
                      <div className="flex flex-wrap gap-2 my-3">
                        {[
                          "overlay",
                          "original",
                          "path",
                          ...(res.regions ? ["regions"] : []),
                          "mask",
                          "skeleton",
                          ...(res.marks.length ? ["landmarks"] : []),
                        ].map((k) => (
                          <button
                            key={k}
                            aria-pressed={layer === k}
                            onClick={() => {
                              L(k);
                              if (!o) O(100);
                            }}
                          >
                            {k === "regions" ? "AI regions" : k}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                  {!refining && (
                    <div className="my-3">
                      {res.paths.slice(0, 2).map((path, i) => (
                        <div key={i} className="text-sm mb-2">
                          <strong>
                            Path {i + 1} · {path.side}
                          </strong>
                          <br />
                          {path.length.toFixed(1)} px long ·{" "}
                          {path.metrics.mean_diameter_px.toFixed(1)} px mean
                          width
                        </div>
                      ))}
                      {res.paths.length > 2 && (
                        <small>See all {res.paths.length} paths below.</small>
                      )}
                    </div>
                  )}
                  {!!res.outlines?.length && (
                    <button disabled={busy} onClick={toggleRefinement}>
                      {refining ? "Cancel edits" : "Refine trace"}
                    </button>
                  )}
                  {!refining && (
                    <div className="my-3">
                      <button
                        disabled={
                          busy ||
                          !!(pts.length || polygons.length || marks.length)
                        }
                        onClick={() => {
                          M("Pan");
                          L("original");
                          setTooth([]);
                          setPlacing(true);
                          resultPanel.current?.scrollIntoView({
                            block: "start",
                          });
                        }}
                      >
                        Outline wisdom tooth
                      </button>
                      <small className="block mt-2">
                        Measure the shortest projected gap to the same-side
                        canal mask in pixels. Verify the canal trace first.
                      </small>
                    </div>
                  )}
                </>
              )}
              {refining && (
                <>
                  <p>
                    Zoom in and drag the gold points to correct the outline.
                    Drag the image to pan. Saving replaces the results with
                    manual measurements.
                  </p>
                  <button
                    disabled={busy || !polygons.length || !!pts.length}
                    onClick={() => analyze(false)}
                  >
                    {busy ? "Recalculating…" : "Save corrected tracing"}
                  </button>
                </>
              )}
            </div>
          )}
          <details key={res ? "result" : "input"} open={!res}>
            <summary>Image adjustments</summary>
            <div className="grid sm:grid-cols-3 gap-4">
              {[
                ["Brightness", b, B],
                ["Contrast", c, C],
                ...(!["original", "mask", "skeleton"].includes(layer)
                  ? [["Opacity", o, O]]
                  : []),
              ].map(([n, v, set]) => (
                <label key={n}>
                  {n} {v}%
                  <input
                    className="block w-full mt-2"
                    type="range"
                    max={n === "Opacity" ? 100 : 200}
                    value={v}
                    onChange={(e) => set(+e.target.value)}
                  />
                </label>
              ))}
            </div>
          </details>
          {res && !refining && (
            <>
              <div className="result-panel">
                {res.experimental && (
                  <>
                    <p className="research-note">
                      {res.warning}{" "}
                      {res.regions.length === 1 &&
                        "An untraced side does not mean the canal is absent."}
                    </p>
                    <details>
                      <summary>AI region scores</summary>
                      <p>
                        {res.regions
                          .map(
                            (row) =>
                              row.side +
                              " · " +
                              Math.round(row.region_score * 100) +
                              "%",
                          )
                          .join(" / ")}
                      </p>
                      <small>
                        Mean region scores are uncalibrated and do not measure
                        tracing accuracy.
                      </small>
                    </details>
                  </>
                )}
                <div className="totals">
                  <span>
                    Skeleton length
                    <strong>{res.total_graph_length_px.toFixed(1)} px</strong>
                  </span>
                  <span>
                    Mask area<strong>{res.area_px.toLocaleString()} px²</strong>
                  </span>
                  <span>
                    Length ratio
                    <strong>
                      {res.length_symmetry_ratio?.toFixed(3) ?? "N/A"}
                    </strong>
                  </span>
                </div>
              </div>
              {res.paths.map((p, i) => (
                <details key={i} open={i === 0}>
                  <summary>
                    Path {i + 1} · {p.side} · {p.length} px
                  </summary>
                  <Plot values={p.widths} />
                  {p.distances.map((d, j) => (
                    <p key={j}>
                      {d.name} to path · {d.distance_px} px
                    </p>
                  ))}
                  {Object.entries(p.metrics).map(([k, v]) => (
                    <p key={k}>
                      {k.replaceAll("_", " ")} · {v ?? "—"}
                    </p>
                  ))}
                </details>
              ))}
              {res.marks.map((m, i) => (
                <p key={i}>
                  {m.name} ({m.xy.join(", ")}){" "}
                  {m.confidence != null && Math.round(m.confidence * 100) + "%"}
                </p>
              ))}
            </>
          )}
        </section>
        <section>
          <h2>Analysis</h2>
          <button
            className="primary"
            disabled={busy || !!tooth || refining || !user.version}
            onClick={() => analyze(true)}
          >
            <Activity />
            {busy ? "Processing X-ray…" : "Run AI analysis"}
          </button>
          {busy && (
            <p role="status">
              Please keep this study open while the server processes your
              request.
            </p>
          )}
          {user.version ? (
            <p>
              {user.wisdom_model
                ? "AI estimates the mandibular canals and lower wisdom teeth, then measures each projected gap."
                : "Automatic tooth detection is unavailable on this server."}{" "}
              Verify tooth identity and canal coverage. The nerve itself is not
              visible on the OPG.
            </p>
          ) : (
            <p>
              This server has no active model. Manual analysis is available.
            </p>
          )}
          <fieldset disabled={!!tooth || busy}>
            <label>
              Manual annotation
              <select
                className="input"
                value={mode}
                onChange={(e) => M(e.target.value)}
              >
                {["Pan", "Canal", ...user.labels].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <p>
              {mode === "Pan"
                ? "Drag to pan. Select Canal to outline a region."
                : mode === "Canal"
                  ? "Click around the canal boundary, then close the polygon."
                  : "Click to place a landmark."}
            </p>
            <div className="flex flex-wrap gap-4 my-4">
              <button
                disabled={pts.length < 3}
                onClick={() => {
                  G([...polygons, pts]);
                  T([]);
                }}
              >
                Close polygon
              </button>
              <button
                onClick={() =>
                  pts.length
                    ? T(pts.slice(0, -1))
                    : marks.length
                      ? K(marks.slice(0, -1))
                      : G(polygons.slice(0, -1))
                }
              >
                Undo
              </button>
            </div>
            <p>
              {polygons.length} regions · {pts.length} vertices · {marks.length}{" "}
              landmarks
            </p>
            <button
              className="primary"
              disabled={
                busy ||
                (!polygons.length && !pts.length) ||
                (pts.length > 0 && pts.length < 3)
              }
              onClick={() => analyze(false)}
            >
              Measure tracing
            </button>
          </fieldset>
          {res && (
            <>
              <h2 className="mt-8">Exports</h2>
              <div className="flex flex-wrap gap-4 mt-4">
                {[
                  "PDF",
                  "CSV",
                  "JSON",
                  "annotated",
                  "original",
                  ...(res.source === "Manual" ? ["annotation"] : []),
                  "overlay",
                  "mask",
                  "skeleton",
                  ...(res.regions ? ["regions"] : []),
                  ...(res.marks.length ? ["landmarks"] : []),
                  "path",
                ].map((k) => (
                  <a download href={source(k.toLowerCase())} key={k}>
                    <Download />
                    {k}
                  </a>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
