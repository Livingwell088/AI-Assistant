import "../styles/header.css"

const Header = (props) => {

    return <div className="header">
        <h3>MING HOUSE AI ASSISTANT</h3>
        <button onClick={props.reset}>Reset</button>
    </div>
}


export default Header;

