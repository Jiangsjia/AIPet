"""语义事件 → 动作（参考 MyAICat 的 AnimationController）。

业务代码只需要说“发生了什么”，不用关心播哪个动作：
    pet.react.working()     # 开始干活（等 AI 回复、消化文件、以后接 Codex/TeleAgent 任务）
    pet.react.success()     # 成功
    pet.react.failed()      # 出错
    pet.react.thinking()    # 在想
以后接 AI 戒指、Codex 任务状态时，也只要调用这里。
"""


class Reactions:
    def __init__(self, pet):
        self.pet = pet

    def idle(self):
        self.pet.idle()

    def thinking(self):
        if not self.pet.busy:
            self.pet.play("curious", loops=None)

    def working(self, busy=True):
        """坐在笔记本后面认真工作，一直到 success / failed。"""
        self.pet.play("work", loops=None, busy=busy)

    def success(self, text=None):
        self.pet.busy = False
        self.pet.play("celebrate", loops=2)
        if text:
            self.pet.say(text, 3000)

    def failed(self, text=None):
        self.pet.busy = False
        self.pet.play("sad", loops=2)
        if text:
            self.pet.say(text, 4000)

    def sleeping(self):
        """睡觉只有一种样子：蜷成一团睡。"""
        if not self.pet.busy:
            self.pet.play("curl_sleep", loops=None)

    def sulking(self, text="哼。"):
        self.pet.start_sulk(text)
