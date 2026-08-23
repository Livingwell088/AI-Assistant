import "./styles/App.css";
import ChatWindow from './components/ChatWindow';



function App() {
  return (
    <div style={{border: "1px solid black"}}>
      {/* <main> */}
        
				<ChatWindow />
				{/* <ChatInput /> */}
      {/* <h1>Ming House AI Assistant</h1>

      <p>
        Backend status:{" "}
        <strong>{backendStatus.status}</strong>
      </p>

      {error && <p>Error: {error}</p>} */}
    {/* </main> */}
    </div>
  )
}

export default App
