// import "../styles/App.css"
import "../styles/fonts.css"
import "../styles/chatWindow.css"
import ChatInput from "./ChatInput"
import {useEffect, useState, useRef} from "react";
import chatApi from "../services/chatApi";
import MessageBubble from "./MessageBubble";
import Header from "./Header"


const ChatWindow = (props) => {

    const [messages, setMessages] = useState([{
                id: crypto.randomUUID(),
                role: "assistant",
                content: "Hello from Ming House AI Assistant!\nType 'Exit' to quit and close the assistant.\nType 'reset' to start a new conversation.",
                timestamp: Date.now(),
                }]);
    const [input, setInput] = useState("");
    const [sessionId, setSessionId] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState("");

    const submitMessage = () => {
        // request = null
        if (sessionId == null) {
            const request = {"message": input}

            const userMessage = {
                id: crypto.randomUUID(),
                role: "user",
                content: input,
                timestamp: Date.now(),
                };

            setMessages(prev => [...prev, userMessage]);

            const result = chatApi.chatAPI.chat(request)
                .then(r => {
                    console.log(r)
                    setSessionId(r.session_id)

                    const assistantMessage = {
                        id: crypto.randomUUID(),
                        role: "assistant",
                        content: r.answer,
                        timestamp: Date.now(),
                        };
                    
                    setMessages(prev => [...prev, assistantMessage]);

                })
                .catch((error) => {
                    console.log(error.message)
                    setError(error.message)
                })

            setInput("")
        }
        else{
            const request = {"session_id": sessionId, "message": input}

            const userMessage = {
                id: crypto.randomUUID(),
                role: "user",
                content: input,
                timestamp: Date.now(),
                };

            setMessages(prev => [...prev, userMessage]);

            const result = chatApi.chatAPI.chat(request)
                .then(r => {
                    console.log(r)
                    setSessionId(r.session_id)

                    const assistantMessage = {
                        id: crypto.randomUUID(),
                        role: "assistant",
                        content: r.answer,
                        timestamp: Date.now(),
                        };
                    
                    setMessages(prev => [...prev, assistantMessage]);

                })
                .catch((error) => {
                    console.log(error.message)
                    setError(error.message)
                })

            setInput("")
        }

        console.log("Submitting")
    }

    useEffect(() => {
        console.log(messages)
    }, [messages])

    const bottomRef = useRef(null)

    useEffect(() => {
        bottomRef.current?.scrollIntoView({
            behavior: "smooth"
        });
    }, [messages])

    const resetChat = () => {
        const request = {"session_id": sessionId}
        chatApi.chatAPI.reset(request)
        .then(r => {
            console.log(r)
            setSessionId(r.session_id)
            setMessages([{
                id: crypto.randomUUID(),
                role: "assistant",
                content: "Hello from Ming House AI Assistant!\nType 'Exit' to quit and close the assistant.\nType 'reset' to start a new conversation.",
                timestamp: Date.now(),
                }])


        })
        .catch((error) => {
            console.log(error.message)
            setError(error.message)
        })
    }



    return <>

        <div className="App teko">
            <Header reset={() => resetChat()}/>
            {/* <ul> */}
            <div className="chatMessages">
                {messages.map((message) => {
                    return <MessageBubble role={message.role} content={message.content}/>
                })}

                <div ref={bottomRef}></div>
            </div>
                
                
            

            
            <ChatInput input={input} setInput={(current) => setInput(current)} submit={() => submitMessage()}/>
        </div>
    </>
}

export default ChatWindow;







