export function VideoBackground() {
  return (
    <div className="fixed inset-0 z-0 bg-background pointer-events-none overflow-hidden">
      <video
        autoPlay
        loop
        muted
        playsInline
        className="absolute inset-0 w-full h-full object-cover scale-105"
      >
        <source src="/12184333_1920_1080_24fps.mp4" type="video/mp4" />
      </video>
      
      {/* Overlay gradient to blend video with the UI nicely and ensure text legibility */}
      <div className="absolute inset-0 bg-black/40 z-10" />
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-background/40 to-background/90 z-10" />
    </div>
  );
}
