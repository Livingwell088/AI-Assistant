import { useEffect, useState } from 'react'
import reactLogo from './assets/react.svg'
import viteLogo from './assets/vite.svg'
import heroImg from './assets/hero.png'
import "./styles/App.css";



function App() {
  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

  const [backendStatus, setBackendStatus] = useState("Checking...")
  const [error, setError] = useState("");

  useEffect(() => {
    async function checkBackend() {
      try {

        console.log("API URL:", API_BASE_URL);

        const response = await fetch(`${API_BASE_URL}/health`)

        if (!response.ok) {
          throw new Error(
          `Backend returned HTTP ${response.status}`
        )
        }

        const data = await response.json();

        setBackendStatus(data.status)     
      }
      catch (requestError) {
        console.error(requestError)
        setBackendStatus("Disconnected")
        setError(requestError.message)
      }
    }

    checkBackend()
  }, [])


  return (
    <>
      <main>
      <h1>Ming House AI Assistant</h1>

      <p>
        Backend status:{" "}
        <strong>{backendStatus}</strong>
      </p>

      {error && <p>Error: {error}</p>}
    </main>
    </>
  )
}

export default App
