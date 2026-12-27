import { useState } from "react";
import { Button, Space, notification } from "antd";
import {
  DownloadOutlined,
  FileMarkdownOutlined,
  FilePdfOutlined,
} from "@ant-design/icons";
import { downloadLatestReport, exportReport } from "../services/ccbApi";

export default function ReportExportButtons({ ecrId, compact = false, showLatest = true }) {
  const [busyKey, setBusyKey] = useState(null);
  const [api, contextHolder] = notification.useNotification();

  const runAction = async (e, key, action, label) => {
    if (e && typeof e.stopPropagation === "function") e.stopPropagation();
    setBusyKey(key);
    try {
      const info = await action();
      api.success({
        message: `${label} ready`,
        description: info.filename || "Report downloaded.",
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: `${label} failed`,
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setBusyKey(null);
    }
  };

  if (compact) {
    return (
      <>
        {contextHolder}
        <Space size={4} onClick={(e) => e.stopPropagation()}>
          <Button
            size="small"
            icon={<FilePdfOutlined />}
            loading={busyKey === "pdf"}
            aria-label="Export PDF"
            onClick={(e) =>
              runAction(e, "pdf", () => exportReport(ecrId, "pdf"), "PDF Report")
            }
          >
            PDF
          </Button>
          <Button
            size="small"
            icon={<FileMarkdownOutlined />}
            loading={busyKey === "md"}
            aria-label="Export Markdown"
            onClick={(e) =>
              runAction(e, "md", () => exportReport(ecrId, "md"), "Markdown Report")
            }
          >
            MD
          </Button>
        </Space>
      </>
    );
  }

  return (
    <>
      {contextHolder}
      <Space wrap>
        <Button
          icon={<FilePdfOutlined />}
          loading={busyKey === "pdf"}
          onClick={(e) =>
            runAction(e, "pdf", () => exportReport(ecrId, "pdf"), "Export PDF")
          }
        >
          Export PDF
        </Button>
        <Button
          icon={<FileMarkdownOutlined />}
          loading={busyKey === "md"}
          onClick={(e) =>
            runAction(e, "md", () => exportReport(ecrId, "md"), "Export Markdown")
          }
        >
          Export Markdown
        </Button>
        {showLatest && (
          <Button
            icon={<DownloadOutlined />}
            loading={busyKey === "latest-pdf"}
            onClick={(e) =>
              runAction(
                e,
                "latest-pdf",
                () => downloadLatestReport(ecrId, "pdf"),
                "Download Latest PDF"
              )
            }
          >
            Latest PDF
          </Button>
        )}
      </Space>
    </>
  );
}
