import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { MeshDistortMaterial } from '@react-three/drei';
import * as THREE from 'three';

export function Nebula() {
  const sphereRef = useRef<THREE.Mesh>(null);

  useFrame((state) => {
    if (sphereRef.current) {
      sphereRef.current.rotation.y = state.clock.elapsedTime * 0.1;
      sphereRef.current.rotation.z = state.clock.elapsedTime * 0.05;
    }
  });

  return (
    <mesh ref={sphereRef} scale={[6, 6, 6]} position={[0, 0, -5]}>
      <sphereGeometry args={[1, 64, 64]} />
      <MeshDistortMaterial
        color="#22d3ee"
        emissive="#9333ea"
        emissiveIntensity={0.8}
        distort={0.4}
        speed={1}
        roughness={0.2}
        metalness={0.8}
        transparent
        opacity={0.3}
      />
    </mesh>
  );
}
