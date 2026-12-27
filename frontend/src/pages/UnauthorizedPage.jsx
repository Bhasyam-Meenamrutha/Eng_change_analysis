import { Button, Result } from "antd";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function UnauthorizedPage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen w-full bg-background2 flex items-center justify-center p-6">
      <Result
        status="403"
        title="Access Restricted"
        subTitle="You do not have permission to view this role's workspace."
        extra={
          <Button
            type="primary"
            onClick={() => navigate(user?.landing_route || "/login", { replace: true })}
          >
            {user ? "Back to My Dashboard" : "Go to Sign In"}
          </Button>
        }
      />
    </div>
  );
}
