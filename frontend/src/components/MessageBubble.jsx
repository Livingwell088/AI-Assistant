import "../styles/messageBubble.css"




const MessageBubble = (props) => {

    return <div className={`messageRow ${props.role}`}>

        <div className="chatMessage">
            {props.content}
        </div>
{/* 
        {(props.role == "user") && <p className="userMessage chatMessage">
            {props.content}
            </p>}

        {(props.role == "assistant") && <p className="assistantMessage chatMessage">
            {props.content}
            </p>} */}

        
    </div>


}



export default MessageBubble;
