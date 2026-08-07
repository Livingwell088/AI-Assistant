import "../styles/messageBubble.css"
import "../styles/fonts.css"




const MessageBubble = (props) => {
    if (props.loading) {
        return (
            <div className="typingIndicator">
                <span></span>
                <span></span>
                <span></span>
            </div>
        );
    }

    return <div>
        <div className={`messageRow ${props.role} teko`}>

            <div className="chatMessage">
                {props.content}
            </div>
        
    </div>

    <div>
        <p className={`roleRow ${props.role}`}>{props.role}   <span>{props.timestamp || ""}</span></p>


    </div>

    </div>
    

}



export default MessageBubble;
