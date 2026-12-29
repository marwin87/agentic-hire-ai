// Background: a planet rising behind the crew. It takes the colour of the working agent.
export default function Sky({ focus }: { focus: number }) {
  return (
    <div className="mc-sky" data-focus={focus} aria-hidden="true">
      <div className="neb n1" />
      <div className="neb n2" />
      <div className="orbit" />
      <div className="orbit o2" />
      <div className="planet" />
      {Array.from({ length: 60 }, (_, i) => {
        // fixed pseudo-random spread, identical on server and client
        const t = 24 + ((i * 7) % 30);
        const size = `${2 + (i % 3)}px`;
        return (
          <i
            key={i}
            className="mote"
            style={{
              left: `${((i * 618) % 1000) / 10}%`,
              top: `${100 + (i % 5) * 2}%`,
              width: size,
              height: size,
              animationDuration: `${t}s`,
              animationDelay: `-${((i * 37) % (t * 10)) / 10}s`,
            }}
          />
        );
      })}
    </div>
  );
}
