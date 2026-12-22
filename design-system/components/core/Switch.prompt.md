Boolean toggle for settings and permissions — on-state fills navy. Red is kept for the mark and primary actions.

```jsx
<Switch checked={onWatch} onChange={setOnWatch} label="Keep on watch" />
```

Controlled: pass `checked` and `onChange(next)`. Optional trailing `label`. Keyboard-accessible (space/enter).
