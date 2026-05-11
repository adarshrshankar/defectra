import { Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { Environment } from '@react-three/drei';
import { Stars } from './Stars';
import { Nebula } from './Nebula';
import { LightTrails } from './LightTrails';

export function SpaceBackground() {
  return (
    <div className="fixed inset-0 z-0 bg-background pointer-events-none">
      <Canvas camera={{ position: [0, 0, 5], fov: 75 }}>
        <ambientLight intensity={0.5} />
        <pointLight position={[10, 10, 10]} intensity={1} color="#a855f7" />
        <pointLight position={[-10, -10, -10]} intensity={0.5} color="#06b6d4" />

        <Suspense fallback={null}>
          <Stars count={3000} />
          <Nebula />
          <LightTrails />
          <Environment preset="night" />
        </Suspense>
      </Canvas>

      <div className="absolute inset-0 z-10 bg-gradient-to-b from-transparent via-background/50 to-background" />
    </div>
  );
}
