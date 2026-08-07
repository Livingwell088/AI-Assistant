import "../styles/header.css"
import logo from "../assets/LogoOneLine.png"
import "../styles/fonts.css"


const Header = (props) => {

    return <div id="header" className="teko">

        <div className="headerCenter">
            <img src={logo} style={{height: "65px"}} />
            <h3 style={{color: "#f5c542"}}> AI ASSISTANT</h3>

        </div>

        <button onClick={props.reset} className="resetButton teko">Reset</button>

        
    </div>
}


export default Header;

