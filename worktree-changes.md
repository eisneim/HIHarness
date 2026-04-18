# worktree-changes.md

## Feature: Task Delete Button (Trash Icon)

在第二列 TaskPanel 的 task header 右上角增加一个 trash icon，可以删除整个 task。

### Changes

#### 1. `frontend/src/actions/act.context.jsx`
- 新增 `removeTask(taskId)` action creator，dispatch `REMOVE_TASK` 事件

#### 2. `frontend/src/reducers/rd.context.jsx`
- 新增 `REMOVE_TASK` case：使用 `$splice` 从 `tasks` 数组中删除指定 task

#### 3. `frontend/src/components/TaskPanel.jsx`
- 导入 `removeTask`
- 新增 `handleRemoveTask(e, taskId)` 方法
- 在 task header 的 badges 后面插入 trash button (`🗑`)，hover 时显示，点击触发 `handleRemoveTask`

#### 4. `frontend/src/styles/index.scss`
- 新增 `&__task-header:hover &__remove-btn--task { opacity: 1; }` hover 显示规则
- 新增 `&__remove-btn--task` 样式块（与 item 级 remove-btn 保持一致的外观）
- `.chat-bubble__body` 的 `max-height` 从 `400px` 改为 `800px`，让文字回复有更多展示空间
