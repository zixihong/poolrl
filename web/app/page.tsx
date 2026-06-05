import PoolTable from "@/components/PoolTable";

export default function Home() {
  return (
    <main>
      <h1>8-BALL POOL</h1>
      <p className="sub">React/Next.js front-end · physics by the Python engine</p>
      <PoolTable />
      <p className="hint">
        Move the mouse to aim · hold and drag the left button to set power, release to
        shoot · arrow keys add spin · on a foul, click a legal spot to place the cue
        ball · sink your group then the 8 to win.
      </p>
    </main>
  );
}
