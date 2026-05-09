package com.tumomito.mobile

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.tumomitoDataStore by preferencesDataStore(name = "tumomito_mobile")

data class StoredSession(
    val token: String = "",
    val baseUrl: String = BuildConfig.DEFAULT_API_BASE_URL,
)

class SessionStore(private val context: Context) {
    private val tokenKey = stringPreferencesKey("token")
    private val baseUrlKey = stringPreferencesKey("base_url")

    val session: Flow<StoredSession> = context.tumomitoDataStore.data.map { preferences ->
        StoredSession(
            token = preferences[tokenKey] ?: "",
            baseUrl = preferences[baseUrlKey] ?: BuildConfig.DEFAULT_API_BASE_URL,
        )
    }

    suspend fun saveToken(token: String) {
        context.tumomitoDataStore.edit { preferences ->
            preferences[tokenKey] = token
        }
    }

    suspend fun saveBaseUrl(baseUrl: String) {
        context.tumomitoDataStore.edit { preferences ->
            preferences[baseUrlKey] = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        }
    }

    suspend fun clearToken() {
        context.tumomitoDataStore.edit { preferences ->
            preferences.remove(tokenKey)
        }
    }
}
