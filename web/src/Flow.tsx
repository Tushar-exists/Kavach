import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { SystemMap, Target } from "./map";

const STEEL = "#8fb3c4", RED = "#ff6b5e", AMBER = "#e9a83a", QUIET = "#56636b";
export const ROW = 40;
const STILL = matchMedia("(prefers-reduced-motion: reduce)").matches;

const colorOf = ({ approved, route }: Target) =>
  !approved ? RED : route === "around" ? AMBER : route === "gateway" ? STEEL : QUIET;

function shieldGeometry() {
  const s = new THREE.Shape();
  s.moveTo(0, 1);
  s.bezierCurveTo(0.3, 0.83, 0.62, 0.75, 0.86, 0.74);
  s.lineTo(0.86, 0.04);
  s.bezierCurveTo(0.86, -0.5, 0.46, -0.86, 0, -1.06);
  s.bezierCurveTo(-0.46, -0.86, -0.86, -0.5, -0.86, 0.04);
  s.lineTo(-0.86, 0.74);
  s.bezierCurveTo(-0.62, 0.75, -0.3, 0.83, 0, 1);
  const geometry = new THREE.ExtrudeGeometry(s, { depth: 0.14, bevelEnabled: true, bevelThickness: 0.1, bevelSize: 0.09, bevelSegments: 6, curveSegments: 24 });
  geometry.translate(0, 0, -0.07);
  return geometry;
}

function Shield({ busy }: { busy: boolean }) {
  const mesh = useRef<THREE.Mesh>(null!);
  const geometry = useMemo(shieldGeometry, []);
  const { gl, scene } = useThree();
  useEffect(() => {
    const generator = new THREE.PMREMGenerator(gl);
    scene.environment = generator.fromScene(new RoomEnvironment(), 0.03).texture;
    return () => generator.dispose();
  }, [gl, scene]);
  useFrame(({ clock, pointer }, delta) => {
    const target = busy ? clock.elapsedTime * 3 : 0.5 + pointer.x * 0.5;
    mesh.current.rotation.y += (target - mesh.current.rotation.y) * Math.min(1, delta * 4);
    mesh.current.rotation.x = -pointer.y * 0.25;
  });
  return (
    <mesh ref={mesh} geometry={geometry} scale={44} rotation={[0, 0.5, 0]}>
      <meshPhysicalMaterial color="#7f98a5" metalness={0.92} roughness={0.32} clearcoat={0.4} />
    </mesh>
  );
}

function Path({ from, to, target, tall }: { from: number; to: number; target: Target; tall: number }) {
  const { width } = useThree((state) => state.size);
  const pulse = useRef<THREE.Mesh>(null!);
  const color = colorOf(target);
  const offset = useMemo(() => Math.random(), []);
  const { curve, geometry } = useMemo(() => {
    const y = (row: number) => tall / 2 - ROW * (row + 0.5);
    const side = y(from) + y(to) >= 0 ? 1 : -1;
    // Calls the gateway sees meet at the shield. The rest pass over or under it.
    const middle = target.route === "gateway" ? 0 : side * Math.max(64, Math.min(tall / 2 - 8, 64 + to * 7));
    const half = width / 2;
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-half, y(from), 0), new THREE.Vector3(-half * 0.62, y(from), 0),
      new THREE.Vector3(0, middle, target.route === "gateway" ? 0 : -60),
      new THREE.Vector3(half * 0.62, y(to), 0), new THREE.Vector3(half, y(to), 0),
    ], false, "centripetal");
    return { curve, geometry: new THREE.TubeGeometry(curve, 90, 0.9, 6) };
  }, [from, to, target, tall, width]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  useFrame(({ clock }) => curve.getPointAt(STILL ? 0.8 : (clock.elapsedTime * 0.16 + offset) % 1, pulse.current.position));
  return (
    <>
      <mesh geometry={geometry}><meshBasicMaterial color={color} transparent opacity={0.6} /></mesh>
      <mesh ref={pulse}><sphereGeometry args={[3.6, 16, 16]} /><meshBasicMaterial color={color} /></mesh>
    </>
  );
}

export default function Flow({ map, tall, busy }: { map: SystemMap; tall: number; busy: boolean }) {
  return (
    <Canvas orthographic camera={{ position: [0, 0, 400], zoom: 1, near: 1, far: 900 }} dpr={[1, 2]} gl={{ alpha: true, antialias: true }}>
      <directionalLight position={[-200, 300, 400]} intensity={2} />
      <Shield busy={busy} />
      {map.links.map(({ from, to }) => <Path key={`${from}-${to}`} from={from} to={to} target={map.targets[to]} tall={tall} />)}
    </Canvas>
  );
}
