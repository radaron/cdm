import { useCallback, useContext, useEffect, useRef, useState } from 'react'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import DeleteIcon from '@mui/icons-material/Delete'
import {
  Avatar,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  FormControl,
  FormLabel,
  IconButton,
  OutlinedInput,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../../api'
import { manageContext } from '../Manage'
import { UserInfo } from '../types'
import {
  copyTextToClipboard,
  formatDateTime,
  formatRelativeTime,
} from '../../util'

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

interface McpTokensProps {
  userInfo: Pick<UserInfo, 'name' | 'email'>
}

export const McpTokens = ({ userInfo }: McpTokensProps) => {
  const { t, i18n } = useTranslation()
  const context = useContext(manageContext)
  const [tokens, setTokens] = useState<McpToken[]>([])
  const [name, setName] = useState('')
  const [generated, setGenerated] = useState<GeneratedToken | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(false)
  const [busy, setBusy] = useState(false)
  const [revokingId, setRevokingId] = useState<number | null>(null)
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
    setRevokingId(token.id)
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
      setRevokingId(null)
    }
  }

  const copy = async () => {
    if (!generated) return
    try {
      await copyTextToClipboard(generated.token)
      context?.setToastData({ message: t('MCP_TOKEN_COPIED'), type: 'success' })
    } catch {
      context?.setToastData({
        message: t('MCP_TOKEN_COPY_ERROR'),
        type: 'error',
      })
    }
  }

  const initials =
    userInfo.name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join('') || userInfo.email.charAt(0).toUpperCase()

  const renderTimeCell = (value: string | null) => (
    <TableCell sx={{ whiteSpace: 'nowrap' }}>
      {value ? (
        <>
          <Typography variant="body2">
            {formatDateTime(value, i18n.language)}
          </Typography>
          <Typography
            variant="caption"
            sx={{ color: 'text.secondary', display: 'block' }}
          >
            {formatRelativeTime(value, i18n.language)}
          </Typography>
        </>
      ) : (
        <Typography variant="body2" sx={{ color: 'text.secondary' }}>
          {t('MCP_TOKEN_NEVER_USED')}
        </Typography>
      )}
    </TableCell>
  )

  return (
    <Box sx={{ maxWidth: { sm: '1000px' }, mx: 'auto', width: '100%' }}>
      <Typography
        variant="h6"
        component="h2"
        sx={{ mb: 2, textAlign: 'center' }}
      >
        {t('MCP_TOKENS_TITLE')}
      </Typography>
      <Box
        component="form"
        onSubmit={generate}
        sx={{ display: 'grid', maxWidth: 400, mx: 'auto', gap: 1, mb: 3 }}
      >
        <Typography
          variant="body2"
          sx={{ color: 'text.secondary', textAlign: 'center', mb: 1 }}
        >
          {t('MCP_TOKENS_DESCRIPTION')}
        </Typography>
        <FormControl>
          <TextField
            type="text"
            placeholder={t('MCP_TOKEN_NAME')}
            value={name}
            onChange={(event) => setName(event.target.value)}
            slotProps={{
              htmlInput: { maxLength: 100, 'aria-label': t('MCP_TOKEN_NAME') },
            }}
            disabled={busy || loading}
            required
          />
        </FormControl>
        <Button
          type="submit"
          variant="contained"
          disabled={busy || loading || !name.trim()}
        >
          {busy && revokingId === null ? (
            <CircularProgress size={20} color="inherit" />
          ) : (
            t('MCP_TOKEN_GENERATE')
          )}
        </Button>
        <Typography
          variant="caption"
          sx={{ color: 'text.secondary', textAlign: 'center' }}
        >
          {t('MCP_TOKENS_PERMISSIONS')}
        </Typography>
      </Box>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
          <CircularProgress aria-label={t('MCP_TOKENS_LOADING')} />
        </Box>
      ) : loadError ? (
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: 2,
            flexWrap: 'wrap',
            borderRadius: 1,
            boxShadow: 1,
            p: 2,
            backgroundColor: 'background.paper',
          }}
        >
          <Typography role="alert" sx={{ color: 'text.secondary' }}>
            {t('MCP_TOKEN_ERROR')}
          </Typography>
          <Button onClick={loadTokens}>{t('MCP_TOKENS_RETRY')}</Button>
        </Box>
      ) : tokens.length === 0 ? (
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'center',
            borderRadius: 1,
            boxShadow: 1,
            p: 2,
            backgroundColor: 'background.paper',
          }}
        >
          <Typography sx={{ color: 'text.secondary' }}>
            {t('MCP_TOKENS_EMPTY')}
          </Typography>
        </Box>
      ) : (
        <Paper variant="outlined" sx={{ overflow: 'hidden' }}>
          <Stack
            direction="row"
            spacing={1.5}
            sx={{ px: 2, py: 1.5, alignItems: 'center' }}
          >
            <Avatar sx={{ width: 36, height: 36, fontSize: '14px' }}>
              {initials}
            </Avatar>
            <Box sx={{ minWidth: 0, flexGrow: 1 }}>
              <Typography variant="subtitle2" noWrap>
                {userInfo.name}
              </Typography>
              <Typography
                variant="caption"
                noWrap
                sx={{ color: 'text.secondary', display: 'block' }}
              >
                {userInfo.email}
              </Typography>
            </Box>
            <Chip
              size="small"
              label={t('MCP_TOKEN_COUNT', { count: tokens.length })}
            />
          </Stack>
          <TableContainer>
            <Table size="small" aria-label={t('MCP_TOKENS_TITLE')}>
              <TableHead>
                <TableRow>
                  <TableCell>{t('MCP_TOKEN_NAME')}</TableCell>
                  <TableCell>{t('TOKEN_TITLE')}</TableCell>
                  <TableCell>{t('SESSION_CREATED')}</TableCell>
                  <TableCell>{t('SESSION_LAST_USED')}</TableCell>
                  <TableCell align="right" />
                </TableRow>
              </TableHead>
              <TableBody>
                {tokens.map((token) => (
                  <TableRow key={token.id} hover>
                    <TableCell
                      component="th"
                      scope="row"
                      sx={{ minWidth: 120, overflowWrap: 'anywhere' }}
                    >
                      {token.name}
                    </TableCell>
                    <TableCell>
                      <Chip
                        label={`${token.prefix}…`}
                        size="small"
                        variant="outlined"
                        sx={{ fontFamily: 'monospace', fontSize: '11px' }}
                      />
                    </TableCell>
                    {renderTimeCell(token.createdAt)}
                    {renderTimeCell(token.lastUsedAt)}
                    <TableCell align="right">
                      <IconButton
                        size="small"
                        disabled={busy}
                        onClick={() => revoke(token)}
                        aria-label={t('MCP_TOKEN_REVOKE_NAMED', {
                          name: token.name,
                        })}
                      >
                        {revokingId === token.id ? (
                          <CircularProgress size={16} />
                        ) : (
                          <DeleteIcon fontSize="small" color="error" />
                        )}
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Paper>
      )}

      <Dialog
        open={generated !== null}
        onClose={() => setGenerated(null)}
        fullWidth
        maxWidth="sm"
        aria-labelledby="mcp-generated-token-title"
      >
        <DialogTitle id="mcp-generated-token-title">
          {t('MCP_TOKEN_CREATED')}
        </DialogTitle>
        <DialogContent>
          <DialogContentText>{t('MCP_TOKEN_SHOWN_ONCE')}</DialogContentText>
          <FormControl fullWidth sx={{ mt: 2 }}>
            <FormLabel htmlFor="mcp-generated-token">
              {t('MCP_TOKEN_VALUE')}
            </FormLabel>
            <OutlinedInput
              id="mcp-generated-token"
              value={generated?.token ?? ''}
              multiline
              minRows={2}
              readOnly
              sx={{ height: 'auto', fontFamily: 'monospace' }}
            />
          </FormControl>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 3, flexWrap: 'wrap', gap: 1 }}>
          <Button onClick={() => setGenerated(null)}>
            {t('MCP_TOKEN_DISMISS')}
          </Button>
          <Button
            onClick={copy}
            variant="contained"
            startIcon={<ContentCopyIcon />}
          >
            {t('MCP_TOKEN_COPY')}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
