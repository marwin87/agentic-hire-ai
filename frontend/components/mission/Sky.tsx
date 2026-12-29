import "./mission.css";

// Background of every page: a rising planet. On the dashboard it takes the colour of the
// working agent (see data-focus in mission.css).
export default function Sky() {
  return (
    <div className="mc-sky" aria-hidden="true">
      <div className="neb n1" />
      <div className="neb n2" />
      <div className="orbit" />
      <div className="orbit o2" />
      <div className="planet" />
      {Array.from({ length: 60 }, (_, index) => {
        // fixed pseudo-random spread, identical on server and client
        const duration = 24 + ((index * 7) % 30);
        const size = `${2 + (index % 3)}px`;
        return (
          <i
            key={index}
            className="mote"
            style={{
              left: `${((index * 618) % 1000) / 10}%`,
              top: `${100 + (index % 5) * 2}%`,
              width: size,
              height: size,
              animationDuration: `${duration}s`,
              animationDelay: `-${((index * 37) % (duration * 10)) / 10}s`,
            }}
          />
        );
      })}
    </div>
  );
}
