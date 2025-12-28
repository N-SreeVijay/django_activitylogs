import { useNavigate } from "react-router-dom";

function Welcome() {
  const navigate = useNavigate();

  return (
    <div style={{ textAlign: "center", marginTop: "100px" }}>
      <h1>Welcome to Secure Auth System</h1>
      <p>OTP · Session Control · Activity Tracking</p>

      <button onClick={() => navigate("/register")}>
        Register
      </button>

      <button onClick={() => navigate("/login")} style={{ marginLeft: "10px" }}>
        Login
      </button>
    </div>
  );
}

export default Welcome;
