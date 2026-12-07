package com.goflex.deposit.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Cuerpo de `POST /api/v1/receptions/scan` (RF-001, RF-002, RF-005). */
@Serializable
data class ScanRequest(
    val id: String,
    @SerialName("sender_id") val senderId: String? = null,
    @SerialName("hash_code") val hashCodeValue: String? = null,
    @SerialName("security_digit") val securityDigit: String? = null,
    @SerialName("confirm_duplicate") val confirmDuplicate: Boolean = false,
)

@Serializable
data class UserSummary(
    val id: String,
    @SerialName("display_name") val displayName: String,
)

@Serializable
data class ClientRead(
    val id: String,
    val name: String,
    @SerialName("external_id") val externalId: String? = null,
    @SerialName("client_kind") val clientKind: String,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class PackageSummary(
    val id: String,
    @SerialName("tracking_code") val trackingCode: String,
    @SerialName("ml_id") val mlId: String? = null,
    val status: String,
    @SerialName("client_id") val clientId: String? = null,
    @SerialName("is_external") val isExternal: Boolean,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class ReceptionRead(
    val id: String,
    val source: String,
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("duplicate_confirmed") val duplicateConfirmed: Boolean,
    @SerialName("previous_reception_id") val previousReceptionId: String? = null,
    @SerialName("registered_by") val registeredBy: UserSummary,
)

@Serializable
data class ReceptionResponse(
    val id: String,
    @SerialName("package") val pkg: PackageSummary,
    val client: ClientRead? = null,
    @SerialName("is_external") val isExternal: Boolean,
    val source: String,
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("duplicate_confirmed") val duplicateConfirmed: Boolean,
    @SerialName("previous_reception_id") val previousReceptionId: String? = null,
    @SerialName("registered_by") val registeredBy: UserSummary,
)

/** RFC 7807 emitido por el backend, con los extras del duplicado. */
@Serializable
data class Problem(
    val type: String? = null,
    val title: String? = null,
    val status: Int? = null,
    val code: String? = null,
    @SerialName("correlation_id") val correlationId: String? = null,
    val detail: String? = null,
    val instance: String? = null,
    @SerialName("requires_confirmation") val requiresConfirmation: Boolean = false,
    @SerialName("previous_reception") val previousReception: ReceptionRead? = null,
)
