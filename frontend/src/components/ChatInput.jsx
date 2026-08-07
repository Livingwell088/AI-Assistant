import {useEffect, useState} from "react";
import "../styles/chatInput.css"


const ChatInput = (props) => {

    const [input, setInput] = useState("")

    return <>
        <div className="chatInput">
            <div className="inputWrapper">
                <input
                    type="text"
                    className="inputBox"
                    placeholder="Ask Ming House AI ..."
                    value={props.input}
                    onChange={(e) => props.setInput(e.target.value)}
                    onKeyDown={(e) => {
                        if (e.key === "Enter") {
                            props.submit()
                        }
                    }}
                    // disabled={props.loading}
                />

                <button
                    className="inputSubmit"
                    onClick={() => props.submit()}
                    disabled={props.loading}
                >
                    -➤
                </button>

                {/* <button
                    className="inputClear"
                    onClick={() => props.setInput("")}
                >
                    ×
                </button> */}
            </div>
        </div>
        
    </>
        
}


export default ChatInput;


