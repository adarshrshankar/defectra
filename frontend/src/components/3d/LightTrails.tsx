import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export function LightTrails() {
  const lineRef = useRef<THREE.Line | null>(null);
  const { geometry, material, line } = useMemo(() => {
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-10, 0, 0),
      new THREE.Vector3(-5, 5, -5),
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(5, -5, 5),
      new THREE.Vector3(10, 0, 0),
    ]);
    const nextGeometry = new THREE.BufferGeometry().setFromPoints(curve.getPoints(50));
    const nextMaterial = new THREE.LineBasicMaterial({
      color: '#ec4899',
      linewidth: 2,
      transparent: true,
      opacity: 0.6,
    });

    return {
      geometry: nextGeometry,
      material: nextMaterial,
      line: new THREE.Line(nextGeometry, nextMaterial),
    };
  }, []);

  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
    },
    [geometry, material],
  );

  useFrame((state) => {
    if (lineRef.current) {
      lineRef.current.position.z = Math.sin(state.clock.elapsedTime * 0.5) * 2;
    }
  });

  return (
    <primitive object={line} ref={lineRef} />
  );
}
