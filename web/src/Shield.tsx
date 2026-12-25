import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { Action, Decision } from "./types";

const COLORS: Record<Action | "idle", string> = {
  idle: "#f5a300", allow: "#12a56b", mask: "#f5a300", flag: "#f5a300", block: "#e5352b",
};
const SHARDS = 700;
const FLIGHT = 0.42;

function shieldGeometry() {
  const s = new THREE.Shape();
  s.moveTo(0, 1);
  s.bezierCurveTo(0.3, 0.83, 0.62, 0.75, 0.86, 0.74);
  s.lineTo(0.86, 0.04);
  s.bezierCurveTo(0.86, -0.5, 0.46, -0.86, 0, -1.06);
  s.bezierCurveTo(-0.46, -0.86, -0.86, -0.5, -0.86, 0.04);
  s.lineTo(-0.86, 0.74);
  s.bezierCurveTo(-0.62, 0.75, -0.3, 0.83, 0, 1);
  const geometry = new THREE.ExtrudeGeometry(s, {
    depth: 0.16, bevelEnabled: true, bevelThickness: 0.09, bevelSize: 0.07, bevelSegments: 8, curveSegments: 32,
  });
  geometry.translate(0, 0, -0.08);
  return geometry;
}

function letterTexture() {
  const canvas = Object.assign(document.createElement("canvas"), { width: 512, height: 512 });
  const pen = canvas.getContext("2d")!;
  pen.font = "800 400px 'Noto Sans Devanagari'";
  pen.textAlign = "center";
  pen.fillStyle = "#11131f";
  pen.fillText("क", 256, 385);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

function Reflections() {
  const { gl, scene } = useThree();
  useEffect(() => {
    const generator = new THREE.PMREMGenerator(gl);
    scene.environment = generator.fromScene(new RoomEnvironment(), 0.03).texture;
    return () => generator.dispose();
  }, [gl, scene]);
  return null;
}

function Body({ last, loading }: { last: Decision | null; loading: boolean }) {
  const group = useRef<THREE.Group>(null!);
  const material = useRef<THREE.MeshPhysicalMaterial>(null!);
  const hitAt = useRef(-10);
  const geometry = useMemo(shieldGeometry, []);
  const letter = useMemo(letterTexture, []);
  const color = useMemo(() => new THREE.Color(), []);
  const { clock } = useThree();

  useEffect(() => {
    if (last) hitAt.current = clock.elapsedTime + FLIGHT;
  }, [last, clock]);

  useFrame(({ pointer }, delta) => {
    const since = clock.elapsedTime - hitAt.current;
    const action = last?.verdict.action;
    const kick = since > 0 ? Math.exp(-since * 6) : 0;
    const heavy = action === "block" ? 1 : 0.35;
    const spin = loading ? clock.elapsedTime * 1.6 : 0;
    const target = pointer.x * 0.45 + Math.sin(clock.elapsedTime * 0.7) * 0.12 + spin;
    group.current.rotation.y += (target - group.current.rotation.y) * Math.min(1, delta * 5);
    group.current.rotation.x = -pointer.y * 0.25 + kick * Math.sin(since * 34) * 0.1 * heavy;
    group.current.position.x = kick * 0.3 * heavy;
    group.current.scale.setScalar(1 + kick * 0.09);
    if (since > 0 || !action) material.current.color.lerp(color.set(COLORS[action ?? "idle"]), Math.min(1, delta * 12));
    material.current.emissive.set(COLORS[action ?? "idle"]);
    material.current.emissiveIntensity = 0.06 + kick * 0.7 * heavy;
  });

  return (
    <group ref={group}>
      <mesh geometry={geometry} castShadow>
        <meshPhysicalMaterial ref={material} color={COLORS.idle} metalness={0.1} roughness={0.38} clearcoat={0.7} clearcoatRoughness={0.25} envMapIntensity={0.55} />
      </mesh>
      {[1, -1].map((side) => (
        <mesh key={side} position={[0, 0, side * 0.176]} rotation={[0, side < 0 ? Math.PI : 0, 0]}>
          <planeGeometry args={[1.35, 1.35]} />
          <meshBasicMaterial map={letter} transparent toneMapped={false} polygonOffset polygonOffsetFactor={-1} />
        </mesh>
      ))}
    </group>
  );
}

/** The message as a swarm: it shatters when blocked, and re-forms on the far side when it isn't. */
function Swarm({ last }: { last: Decision | null }) {
  const mesh = useRef<THREE.InstancedMesh>(null!);
  const startedAt = useRef(-10);
  const { clock } = useThree();
  const seeds = useMemo(
    () => Array.from({ length: SHARDS }, () => ({
      a: Math.random(), y: Math.random() - 0.5, z: Math.random() - 0.5,
      angle: (Math.random() - 0.5) * 2.4, lift: (Math.random() - 0.5) * 2.4, speed: 1.2 + Math.random() * 3.6,
    })),
    [],
  );
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tint = useMemo(() => new THREE.Color(), []);

  useEffect(() => {
    if (!last) return;
    startedAt.current = clock.elapsedTime;
    const { action } = last.verdict;
    seeds.forEach((seed, i) => {
      const hidden = action === "mask" && seed.a > 0.55 && seed.a < 0.8;
      mesh.current.setColorAt(i, tint.set(action === "block" ? "#ff5a4d" : hidden ? "#f5a300" : "#c9cfda"));
    });
    if (mesh.current.instanceColor) mesh.current.instanceColor.needsUpdate = true;
  }, [last, clock, seeds, tint]);

  useFrame(() => {
    const t = clock.elapsedTime - startedAt.current;
    mesh.current.visible = t < 1.7;
    if (!mesh.current.visible || !last) return;
    const blocked = last.verdict.action === "block";
    seeds.forEach((seed, i) => {
      const start = seed.a * 0.12;
      const flight = Math.min(1, Math.max(0, (t - start) / FLIGHT));
      const after = Math.max(0, t - start - FLIGHT);
      let x = -6.4 + (6.4 - 0.75) * flight ** 2.2 - seed.a * 0.9 * (1 - flight);
      let y = seed.y * (0.75 - flight * 0.25);
      let z = seed.z * 0.5 + 0.3;
      let size = 0.055;
      if (after > 0 && blocked) {
        const spread = 1 - Math.exp(-3 * after);
        x -= Math.cos(seed.angle) * seed.speed * spread;
        y += Math.sin(seed.angle + seed.lift) * seed.speed * spread - 2.2 * after ** 2;
        z += seed.lift * spread;
        size *= Math.max(0, 1 - after / 1.1);
      } else if (after > 0) {
        x += (1 - Math.exp(-4 * after)) * 7.4;
        z += Math.sin(Math.min(1, after * 2.4) * Math.PI) * 0.6;
        size *= Math.max(0, 1 - after / 1.05);
      }
      dummy.position.set(x, y, z);
      dummy.rotation.set(t * seed.speed, t * seed.lift * 3, 0);
      dummy.scale.setScalar(size * Math.min(1, t * 9));
      dummy.updateMatrix();
      mesh.current.setMatrixAt(i, dummy.matrix);
    });
    mesh.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, SHARDS]} frustumCulled={false} visible={false}>
      <boxGeometry />
      <meshStandardMaterial roughness={0.6} envMapIntensity={0.6} />
    </instancedMesh>
  );
}

export default function Shield(props: { last: Decision | null; loading: boolean }) {
  return (
    <Canvas className="canvas" camera={{ position: [0, 0, 5.4], fov: 27 }} dpr={[1, 2]} gl={{ toneMapping: THREE.NoToneMapping }} aria-hidden="true">
      <Reflections />
      <directionalLight position={[3, 5, 6]} intensity={1.5} />
      <Body {...props} />
      <Swarm last={props.last} />
    </Canvas>
  );
}
