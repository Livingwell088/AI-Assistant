import { useEffect, useState } from 'react'
import reactLogo from './assets/react.svg'
import viteLogo from './assets/vite.svg'
import heroImg from './assets/hero.png'
import "./styles/App.css";
import chatApi from './services/chatApi';
import ChatWindow from './components/ChatWindow';
import ChatInput from './components/ChatInput';
import Header from './components/Header';



function App() {
  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

  const [backendStatus, setBackendStatus] = useState("Checking...")
  const [error, setError] = useState("");

  useEffect(() => {
    async function checkBackend() {
      try{
        const result = await chatApi.healthAPI.health()
        console.log(result)
        setBackendStatus(result)

      }
      catch (error) {
        console.log(error.message)
      }
      
    }

    async function chat(request) {
      try{
				console.log(request)
				const result = await chatApi.chatAPI.chat(request)

				// console.log(result)
      }
      catch (error) {
        console.log(error.message)
        
      }
    }

    // checkBackend()
		const test = {
					"message": "How much is Shrimp w. Lobster Sauce?"
				}
		const test2 = {
			"session_id": "fa63ec01-ccde-4986-bd34-93b14d824ef1",
			"message": "What about the pint?"
		}
		// chat(test)
		// chat(test2)
  }, [])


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
