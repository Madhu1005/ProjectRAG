import AskPage from "./pages/Ask";

export default function App() {
  return (
    <div>
      <header className="header">
        <div className="header-inner">
          <h1 style={{ margin: 0, fontSize: 18 }}>KnowViz Demo</h1>
          <span className="muted">RAG with Graph Trace</span>
        </div>
      </header>
      <main className="container">
        <AskPage />
      </main>
    </div>
  );
}
