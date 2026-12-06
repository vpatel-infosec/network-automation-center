import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from app.api.auth import get_current_user
from app.models.device import Device

router = APIRouter()

VENDOR_LATEST_VERSIONS = {
    "cisco": {
        "latestOs": "17.12.01",
        "name": "Cisco IOS-XE / NX-OS",
        "advisoryUrl": "https://software.cisco.com",
    },
    "aruba": {
        "latestOs": "10.13.00",
        "name": "ArubaOS-CX",
        "advisoryUrl": "https://asp.arubanetworks.com",
    },
    "juniper": {
        "latestOs": "23.4R1",
        "name": "Junos OS",
        "advisoryUrl": "https://support.juniper.net",
    },
    "ubiquiti": {
        "latestOs": "3.2.12",
        "name": "UniFi OS / EdgeOS",
        "advisoryUrl": "https://ui.com/download",
    },
    "generic": {"latestOs": "N/A", "name": "Generic SSH", "advisoryUrl": ""},
}


def _isoformat(value):
    return value.isoformat() if value else None


async def _aggregate(collection, pipeline):
    return await collection.aggregate(pipeline).to_list(length=None)


@router.get("/summary", dependencies=[Depends(get_current_user)])
async def summary():
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=7)
    stale_before = now - timedelta(days=1)

    device_collection = Device.get_motor_collection()
    database = device_collection.database
    jobs_collection = database["jobs"]
    configs_collection = database["configversions"]
    audit_collection = database["auditlogs"]

    (
        total,
        reachable,
        by_vendor,
        by_type,
        jobs_by_status,
        recent_jobs,
        recent_audit,
        backups_per_day,
        latest_per_device,
        config_total,
        stale_backups,
        devices_with_os,
    ) = await asyncio.gather(
        device_collection.count_documents({}),
        device_collection.count_documents({"status.reachable": True}),
        _aggregate(
            device_collection,
            [
                {"$group": {"_id": "$vendor", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ],
        ),
        _aggregate(
            device_collection,
            [
                {"$group": {"_id": "$deviceType", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ],
        ),
        _aggregate(
            jobs_collection,
            [
                {"$match": {"createdAt": {"$gte": since}}},
                {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            ],
        ),
        jobs_collection.find(
            {}, {"name": 1, "type": 1, "status": 1, "createdAt": 1}
        )
        .sort("createdAt", -1)
        .limit(8)
        .to_list(length=8),
        audit_collection.find(
            {}, {"userName": 1, "action": 1, "entity": 1, "entityId": 1, "createdAt": 1}
        )
        .sort("createdAt", -1)
        .limit(10)
        .to_list(length=10),
        _aggregate(
            configs_collection,
            [
                {"$match": {"createdAt": {"$gte": since}}},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": "%Y-%m-%d",
                                "date": "$createdAt",
                            }
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$sort": {"_id": 1}},
            ],
        ),
        _aggregate(
            configs_collection,
            [
                {"$sort": {"device": 1, "version": -1}},
                {
                    "$group": {
                        "_id": "$device",
                        "version": {"$first": "$version"},
                        "createdAt": {"$first": "$createdAt"},
                        "size": {"$first": "$size"},
                    }
                },
                {
                    "$lookup": {
                        "from": "devices",
                        "localField": "_id",
                        "foreignField": "_id",
                        "as": "device",
                    }
                },
                {"$unwind": "$device"},
                {
                    "$project": {
                        "_id": 0,
                        "deviceId": {"$toString": "$_id"},
                        "name": "$device.name",
                        "host": "$device.host",
                        "vendor": "$device.vendor",
                        "deviceType": "$device.deviceType",
                        "version": 1,
                        "createdAt": 1,
                        "size": 1,
                    }
                },
                {"$sort": {"createdAt": -1}},
                {"$limit": 50},
            ],
        ),
        configs_collection.count_documents({}),
        device_collection.count_documents(
            {
                "$or": [
                    {"status.lastBackupAt": {"$exists": False}},
                    {"status.lastBackupAt": {"$lt": stale_before}},
                ]
            }
        ),
        device_collection.find(
            {}, {"name": 1, "vendor": 1, "osVersion": 1}
        ).to_list(length=None),
    )

    vendor_notifications = []
    for vendor, info in VENDOR_LATEST_VERSIONS.items():
        if vendor == "generic":
            continue
        vendor_devices = [device for device in devices_with_os if device.get("vendor") == vendor]
        outdated_devices = [
            device
            for device in vendor_devices
            if (device.get("osVersion") or "").strip()
            and (device.get("osVersion") or "").strip() != info["latestOs"]
        ]
        if vendor_devices:
            vendor_notifications.append(
                {
                    "vendor": vendor,
                    "vendorName": info["name"],
                    "latestOs": info["latestOs"],
                    "advisoryUrl": info["advisoryUrl"],
                    "totalDevices": len(vendor_devices),
                    "outdatedCount": len(outdated_devices),
                    "outdatedDevices": [
                        {
                            "id": str(device["_id"]),
                            "name": device.get("name", ""),
                            "currentOs": device.get("osVersion") or "",
                        }
                        for device in outdated_devices
                    ],
                }
            )

    return {
        "appVersion": "1.0.0",
        "vendorLatestVersions": VENDOR_LATEST_VERSIONS,
        "vendorNotifications": vendor_notifications,
        "devices": {
            "total": total,
            "reachable": reachable,
            "unreachable": max(0, total - reachable),
            "byVendor": by_vendor,
            "byType": by_type,
            "staleBackups": stale_backups,
        },
        "jobs": {
            "byStatus": jobs_by_status,
            "recent": [
                {
                    "_id": str(job["_id"]),
                    "name": job.get("name", ""),
                    "type": job.get("type", ""),
                    "status": job.get("status", ""),
                    "createdAt": _isoformat(job.get("createdAt")),
                }
                for job in recent_jobs
            ],
        },
        "configs": {
            "total": config_total,
            "backupsPerDay": backups_per_day,
            "latestPerDevice": [
                {**row, "createdAt": _isoformat(row.get("createdAt"))}
                for row in latest_per_device
            ],
        },
        "audit": [
            {
                "_id": str(entry["_id"]),
                "userName": entry.get("userName", "system"),
                "action": entry.get("action", ""),
                "entity": entry.get("entity", ""),
                "entityId": entry.get("entityId", ""),
                "createdAt": _isoformat(entry.get("createdAt")),
            }
            for entry in recent_audit
        ],
        "generatedAt": now.isoformat(),
    }
