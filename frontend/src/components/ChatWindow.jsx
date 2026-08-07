// import "../styles/App.css"
import "../styles/fonts.css"
import "../styles/chatWindow.css"
import ChatInput from "./ChatInput"
import {useEffect, useState, useRef} from "react";
import chatApi from "../services/chatApi";
import MessageBubble from "./MessageBubble";
import Header from "./Header"
// import background from "../assets/building.png"

const ChatWindow = (props) => {

    const WELCOME_MESSAGE = {
                id: crypto.randomUUID(),
                role: "assistant",
                content: "Hello from Ming House AI Assistant!\nIt is important to know that I am just an AI assistant and my answers may be wrong.\nType 'Exit' to quit and close the assistant.\nType 'reset' to start a new conversation.",
                timestamp: Date.now(),
                }

    const [messages, setMessages] = useState(() => {
        const storedMessages = localStorage.getItem("messages")

        if (storedMessages) {
            return JSON.parse(storedMessages)
        }

        return [WELCOME_MESSAGE]
    });

    const [input, setInput] = useState("");

    const [sessionId, setSessionId] = useState(() => {
        return localStorage.getItem("sessionId")
    });

    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState("");

    const submitMessage = async () => {
        // request = null
        if (isLoading) return;
        if (!input.trim()) return;

        const request = sessionId == null ? {message: input} : {session_id: sessionId, message: input}

        const userMessage = {
                id: crypto.randomUUID(),
                role: "user",
                content: input,
                timestamp: Date.now(),
                };

        setMessages(prev => [...prev, userMessage]);

        setInput("")
        setIsLoading(true)

        try {
            const result = await chatApi.chatAPI.chat(request)

            setSessionId(result.session_id)

            const assistantMessage = {
                    id: crypto.randomUUID(),
                    role: "assistant",
                    content: result.answer,
                    timestamp: Date.now(),
                    };
                
            setMessages(prev => [...prev, assistantMessage]);

            }
        catch (error) {
            console.error(error)
            setError(error.message)

            const assistantMessage = {
                    id: crypto.randomUUID(),
                    role: "assistant",
                    content: "Sorry, something went wrong.",
                    timestamp: Date.now(),
                    };
                
            setMessages(prev => [...prev, assistantMessage]);
        }
        finally {
            setIsLoading(false)
            setInput("")

        }

    }

    const resetChat = async () => {

        try {
            if (sessionId) {
                await chatApi.chatAPI.reset({
                    session_id: sessionId
                })
            }

            localStorage.removeItem("messages")
            localStorage.removeItem("sessionId")

            setSessionId(null)
            setMessages([WELCOME_MESSAGE])
            setError("")
        }

        catch (error) {
            console.error(error)
            setError(error.message)
        }
        // const request = {"session_id": sessionId}
        // chatApi.chatAPI.reset(request)
        // .then(r => {
        //     console.log(r)
        //     setSessionId(r.session_id)
        //     setMessages([{
        //         ...WELCOME_MESSAGE,
        //         id: crypto.randomUUID(),
        //         timestamp: Date.now(),
        //     }])


        // })
        // .catch((error) => {
        //     console.log(error.message)
        //     setError(error.message)
        // })
    }


    useEffect(() => {
        localStorage.setItem("messages", JSON.stringify(messages))
        console.log(messages)
    }, [messages])

    useEffect(() => {
        if (sessionId) {
            localStorage.setItem("sessionId", sessionId)
        }
    }, [sessionId])

    const bottomRef = useRef(null)

    useEffect(() => {
        bottomRef.current?.scrollIntoView({
            behavior: "smooth"
        });
    }, [messages, isLoading])

    



    return <>

{/* style={{backgroundImage: `url(${background})`}} */}
        <div className="App teko" > 
            <Header reset={() => resetChat()}/>
            {/* <ul> */}
            <div className="chatMessages">
                {messages.map((message) => {
                    const dateObject = new Date(message.timestamp);
                    return <MessageBubble key={message.id} role={message.role} content={message.content} timestamp={dateObject.toLocaleDateString() + " " + dateObject.toLocaleTimeString()}/>
                })}

                {isLoading && (
                    
                    <MessageBubble 
                    role="assistant"
                    // content="..."
                    loading={true}
                    />
                )}

                <div ref={bottomRef}></div>
            </div>
            
            <ChatInput input={input} setInput={(current) => setInput(current)} submit={() => submitMessage()} loading={isLoading}/>
        </div>
    </>
}

export default ChatWindow;







