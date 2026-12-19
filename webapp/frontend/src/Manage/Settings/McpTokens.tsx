import { useCallback, useContext, useEffect, useRef, useState } from 'react'
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Stack,
  TextField,
  Typography,
} from '@mui/material'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../../api'
import { manageContext } from '../Manage'

interface McpToken {
  id: number
  name: string
  prefix: string
  createdAt: string
  lastUsedAt: string | null
}

interface GeneratedToken extends McpToken {
  token: string
}

const TOKEN_URL = '/api/users/me/mcp-tokens/'

export const McpTokens = () => {
  const { t, i18n } = useTranslation()
  const context = useContext(manageContext)
  const [tokens, setTokens] = useState<McpToken[]>([])
  const [name, setName] = useState('')
  const [generated, setGenerated] = useState<GeneratedToken | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(false)
  const [busy, setBusy] = useState(false)
  const pending = useRef(false)

  const loadTokens = useCallback(async () => {
    setLoading(true)
    setLoadError(false)
    try {
      const response = await apiFetch(TOKEN_URL)
      if (!response.ok) throw new Error('load')
      const body = await response.json()
      setTokens(body.data)
    } catch {
      setLoadError(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadTokens()
  }, [loadTokens])

  const showError = () => {
    context?.setToastData({ message: t('MCP_TOKEN_ERROR'), type: 'error' })
  }

  const generate = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (pending.current || !name.trim()) return
    pending.current = true
    setBusy(true)
    setGenerated(null)
    try {
      const response = await apiFetch(TOKEN_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim() }),
      })
      if (!response.ok) throw new Error('generate')
      const created: GeneratedToken = await response.json()
      setGenerated(created)
      // Keep the plaintext only in the one-time display state.
      const { token: _token, ...metadata } = created
      setTokens((current) => [metadata, ...current])
      setName('')
      context?.setToastData({
        message: t('MCP_TOKEN_CREATED'),
        type: 'success',
      })
    } catch {
      showError()
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  const revoke = async (token: McpToken) => {
    if (
      pending.current ||
      !window.confirm(t('MCP_TOKEN_REVOKE_CONFIRM', { name: token.name }))
    )
      return
    pending.current = true
    setBusy(true)
    try {
      const response = await apiFetch(`${TOKEN_URL}${token.id}/`, {
        method: 'DELETE',
      })
      if (!response.ok) throw new Error('revoke')
      setTokens((current) => current.filter((item) => item.id !== token.id))
      setGenerated((current) => (current?.id === token.id ? null : current))
      context?.setToastData({
        message: t('MCP_TOKEN_REVOKED'),
        type: 'success',
      })
    } catch {
      showError()
    } finally {
      pending.current = false
      setBusy(false)
    }
  }

  const copy = async () => {
    if (!generated) return
    try {
      await navigator.clipboard.writeText(generated.token)
      context?.setToastData({ message: t('MCP_TOKEN_COPIED'), type: 'success' })
    } catch {
      context?.setToastData({
        message: t('MCP_TOKEN_COPY_ERROR'),
        type: 'error',
      })
    }
  }

  const formatDate = (value: string) =>
    new Date(value).toLocaleString(i18n.language)

  return (
    <Stack spacing={2} sx={{ maxWidth: 600, margin: '0 auto' }}>
      <Typography variant="h6" component="h2">
        {t('MCP_TOKENS_TITLE')}
      </Typography>
      <Typography variant="body2">{t('MCP_TOKENS_DESCRIPTION')}</Typography>
      <Alert severity="info">{t('MCP_TOKENS_PERMISSIONS')}</Alert>
      <Box
        component="form"
        onSubmit={generate}
        sx={{ display: 'flex', gap: 1 }}
      >
        <TextField
          label={t('MCP_TOKEN_NAME')}
          value={name}
          onChange={(event) => setName(event.target.value)}
          slotProps={{ htmlInput: { maxLength: 100 } }}
          disabled={busy || loading}
          required
          fullWidth
        />
        <Button
          type="submit"
          variant="contained"
          disabled={busy || loading || !name.trim()}
        >
          {t('MCP_TOKEN_GENERATE')}
        </Button>
      </Box>
      {generated && (
        <Stack spacing={1}>
          <Alert severity="warning">{t('MCP_TOKEN_SHOWN_ONCE')}</Alert>
          <TextField
            label={t('MCP_TOKEN_VALUE')}
            value={generated.token}
            slotProps={{ input: { readOnly: true } }}
            fullWidth
          />
          <Stack direction="row" spacing={1}>
            <Button onClick={copy}>{t('MCP_TOKEN_COPY')}</Button>
            <Button onClick={() => setGenerated(null)}>
              {t('MCP_TOKEN_DISMISS')}
            </Button>
          </Stack>
        </Stack>
      )}
      {loading ? (
        <CircularProgress size={24} aria-label={t('MCP_TOKENS_LOADING')} />
      ) : loadError ? (
        <Alert
          severity="error"
          action={<Button onClick={loadTokens}>{t('MCP_TOKENS_RETRY')}</Button>}
        >
          {t('MCP_TOKEN_ERROR')}
        </Alert>
      ) : tokens.length === 0 ? (
        <Typography variant="body2">{t('MCP_TOKENS_EMPTY')}</Typography>
      ) : (
        tokens.map((token) => (
          <Box
            key={token.id}
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 2,
              borderTop: 1,
              borderColor: 'divider',
              pt: 2,
            }}
          >
            <Box sx={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
              <Typography>{token.name}</Typography>
              <Typography variant="body2" color="text.secondary">
                {token.prefix}…
              </Typography>
              <Typography variant="body2">
                {t('MCP_TOKEN_CREATED_AT', {
                  date: formatDate(token.createdAt),
                })}
              </Typography>
              <Typography variant="body2">
                {t('MCP_TOKEN_LAST_USED', {
                  date: token.lastUsedAt
                    ? formatDate(token.lastUsedAt)
                    : t('MCP_TOKEN_NEVER_USED'),
                })}
              </Typography>
            </Box>
            <Button
              color="error"
              disabled={busy}
              onClick={() => revoke(token)}
              aria-label={t('MCP_TOKEN_REVOKE_NAMED', { name: token.name })}
            >
              {t('MCP_TOKEN_REVOKE')}
            </Button>
          </Box>
        ))
      )}
    </Stack>
  )
}
