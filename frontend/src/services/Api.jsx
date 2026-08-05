import axios from "axios";


const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// function Api() {

//     const axiosConfig = {
//         headers: {
//             Accept: "application/json",
//             "Content-Type": "application/json"
//         },
//         timeout: 10000
//     }
//     axiosConfig.baseURL = API_BASE_URL;

//     return axios.create(axiosConfig)
// }

const Api = axios.create({
    baseURL: API_BASE_URL,
    timeout: 10000,
    headers: {
        Accept: "application/json",
        "Content-Type": "application/json"
    }
})

export default Api;
