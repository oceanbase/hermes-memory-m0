# After install — seekdb M0

Plugin files are in `$HERMES_HOME/plugins/m0/`. This plugin has **no extra pip packages** (stdlib HTTP only).

## Next steps

1. **Activate the provider**

   ```bash
   hermes memory setup
   ```

   Select **seekdb M0** (provider id: `m0`), or:

   ```bash
   hermes config set memory.provider m0
   ```

2. **Set your Access Key** in `$HERMES_HOME/.env`:

   ```bash
   M0_API_KEY=ak_...
   ```

   Create an instance and key: see [README.md](README.md#obtaining-an-access-key).

3. **Verify**

   ```bash
   hermes memory status
   hermes m0 doctor
   ```

4. **Optional tuning** — edit `$HERMES_HOME/m0.json` (`auto_recall`, `auto_capture`, `recall_limit`, etc.). See [README.md](README.md#config).

## Need help?

- [README.md](README.md)
- [M0 API overview](https://m0.seekdb.ai/SKILL.md)
